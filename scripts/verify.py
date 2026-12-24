"""Verify hostname, OSPF Full neighbors (by Router ID), and OSPF routes against inventory.yaml."""
import argparse
import json
import sys
import time
from pathlib import Path

from netmiko import ConnectHandler

from devices import connection, load_routers

ATTEMPTS = 12
INTERVAL = 5


def expected_neighbors(routers):
    """Map each router name to the set of peer Router IDs sharing a link subnet."""
    peers = {name: set() for name in routers}
    items = list(routers.items())
    for i, (name_a, info_a) in enumerate(items):
        links_a = set(info_a.get("links", []))
        for name_b, info_b in items[i + 1 :]:
            if links_a & set(info_b.get("links", [])):
                peers[name_a].add(info_b["loopback"])
                peers[name_b].add(info_a["loopback"])
    return peers


def inventory_link_errors(routers):
    """A link joins exactly two routers, so its subnet must appear in exactly two of them."""
    owners = {}
    for name, info in routers.items():
        for link in info.get("links", []):
            owners.setdefault(link, []).append(name)
    return [
        f"link {link} is listed on {len(names)} router(s): {', '.join(names)} (expected 2)"
        for link, names in owners.items()
        if len(names) != 2
    ]


def missing_ospf_links(running_cfg, links):
    """Inventory links that have no 'network <link> area 0' line on the router."""
    configured = {line.strip() for line in running_cfg.splitlines()}
    return [link for link in links if f"network {link} area 0" not in configured]


def extract_hostname(running_cfg):
    for line in running_cfg.splitlines():
        stripped = line.strip()
        if stripped.startswith("hostname "):
            return stripped.split(None, 1)[1].strip()
    return None


def extract_full_neighbors(neighbor_json_text):
    data = json.loads(neighbor_json_text)
    full_ids = set()
    for router_id, entries in data.get("neighbors", {}).items():
        if any(str(entry.get("state", "")).startswith("Full") for entry in entries):
            full_ids.add(router_id)
    return full_ids


def has_ospf_route(route_data, prefix):
    entries = route_data.get(prefix, [])
    return any(
        entry.get("protocol") == "ospf" and entry.get("selected", False)
        for entry in entries
    )


def check_once(routers, expected_peers):
    all_ok = True
    lines = []

    for error in inventory_link_errors(routers):
        all_ok = False
        lines.append(f"[FAIL] inventory.yaml: {error}")

    for name, info in routers.items():
        hostname = info["hostname"]
        try:
            with ConnectHandler(**connection(info)) as conn:
                running_cfg = conn.send_command("show running-config")
                neighbor_json = conn.send_command("show ip ospf neighbor json")
                route_json = conn.send_command("show ip route ospf json")
        except Exception as exc:
            all_ok = False
            lines.append(f"[FAIL] {hostname} ({name}): cannot connect ({exc})")
            continue

        actual_host = extract_hostname(running_cfg)
        host_ok = actual_host == hostname
        all_ok = all_ok and host_ok
        status = "PASS" if host_ok else "FAIL"
        lines.append(
            f"[{status}] {hostname}: hostname is '{actual_host}' (expected '{hostname}')"
        )

        for link in missing_ospf_links(running_cfg, info.get("links", [])):
            all_ok = False
            lines.append(f"[FAIL] {hostname}: OSPF is not configured on inventory link {link}")

        try:
            actual_full = extract_full_neighbors(neighbor_json)
        except json.JSONDecodeError:
            all_ok = False
            lines.append(f"[FAIL] {hostname}: invalid JSON from 'show ip ospf neighbor json'")
            actual_full = None

        if actual_full is not None:
            want_full = expected_peers[name]
            nbr_ok = actual_full == want_full
            all_ok = all_ok and nbr_ok
            status = "PASS" if nbr_ok else "FAIL"
            lines.append(
                f"[{status}] {hostname}: OSPF Full neighbors {sorted(actual_full)} "
                f"(expected {sorted(want_full)})"
            )

        try:
            route_data = json.loads(route_json)
        except json.JSONDecodeError:
            all_ok = False
            lines.append(f"[FAIL] {hostname}: invalid JSON from 'show ip route ospf json'")
            continue

        for other, other_info in routers.items():
            if other == name:
                continue
            other_host = other_info["hostname"]
            targets = [
                ("loopback", f"{other_info['loopback']}/32"),
                ("LAN", other_info["lan"]),
            ]
            for label, prefix in targets:
                ok = has_ospf_route(route_data, prefix)
                all_ok = all_ok and ok
                status = "PASS" if ok else "FAIL"
                lines.append(
                    f"[{status}] {hostname}: OSPF route to {other_host} {label} {prefix}"
                )

    for line in lines:
        print(line)
    return all_ok


def save_all(routers):
    all_saved = True
    for name, info in routers.items():
        hostname = info["hostname"]
        try:
            with ConnectHandler(**connection(info)) as conn:
                out = conn.save_config()
        except Exception as exc:
            print(f"[FAIL] {hostname} ({name}): save failed ({exc})")
            all_saved = False
            continue

        error_lines = [
            line.strip()
            for line in out.splitlines()
            if line.strip().startswith("%")
        ]
        if error_lines:
            for err in error_lines:
                print(f"[FAIL] {hostname} ({name}): save error: {err}")
            all_saved = False
            continue

        msg_lines = [
            line.strip()
            for line in out.splitlines()
            if line.strip() and not line.strip().endswith("#")
        ]
        summary = " | ".join(msg_lines[-2:]) if msg_lines else "done"
        print(f"[SAVE] {hostname} ({name}): {summary}")
    return all_saved


def main():
    parser = argparse.ArgumentParser(description="Verify OSPF state and optionally save configs.")
    parser.add_argument("--save", action="store_true", help="Save running-config on PASS only.")
    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent
    routers = load_routers(script_dir / "inventory.yaml")
    expected_peers = expected_neighbors(routers)

    passed = False
    for attempt in range(1, ATTEMPTS + 1):
        print(f"\n##### Attempt {attempt}/{ATTEMPTS}")
        if check_once(routers, expected_peers):
            passed = True
            break
        if attempt < ATTEMPTS:
            print(f"Not ready yet, retrying in {INTERVAL} seconds...")
            time.sleep(INTERVAL)

    if passed:
        if args.save:
            if not save_all(routers):
                print("\n[INFO] Verification passed, but saving configuration FAILED.")
                print("\nRESULT: FAIL")
                sys.exit(1)
        print("\nRESULT: PASS")
        sys.exit(0)

    if args.save:
        print("\n[INFO] Verification failed; configuration was NOT saved.")
    print("\nRESULT: FAIL")
    sys.exit(1)


if __name__ == "__main__":
    main()
