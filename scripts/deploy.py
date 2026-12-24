"""Render Jinja2 OSPF config from inventory.yaml and push to routers (without saving)."""
import argparse
import sys
from pathlib import Path

from jinja2 import Environment, FileSystemLoader
from netmiko import ConnectHandler

from devices import connection, load_routers


def main():
    parser = argparse.ArgumentParser(description="Deploy FRR OSPF config from inventory and template.")
    parser.add_argument("--dry-run", action="store_true", help="Print rendered config without pushing.")
    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent
    env = Environment(
        loader=FileSystemLoader(script_dir / "templates"),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    template = env.get_template("ospf.j2")
    routers = load_routers(script_dir / "inventory.yaml")

    for name, info in routers.items():
        hostname = info["hostname"]
        config = template.render(**info)

        print(f"========== {hostname} ({name}): configuration ==========")
        print(config)
        if args.dry_run:
            continue

        try:
            with ConnectHandler(**connection(info)) as conn:
                output = conn.send_config_set(config.splitlines())
        except Exception as exc:
            reason = str(exc).strip().splitlines()
            print(f"[FAIL] {hostname} ({name}): cannot configure {info['host']} "
                  f"({reason[0] if reason else type(exc).__name__})")
            sys.exit(1)

        print(f"---------- {hostname} ({name}): router output ----------")
        print(output)

        error_lines = [
            line.strip()
            for line in output.splitlines()
            if line.strip().startswith("%")
        ]
        if error_lines:
            for err in error_lines:
                print(f"[FAIL] {hostname}: {err}")
            sys.exit(1)

        print(f"[OK] {hostname}: configuration applied (not saved)")


if __name__ == "__main__":
    main()
