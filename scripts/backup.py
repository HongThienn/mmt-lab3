"""Backup running-config of every router to backups/<hostname>-<timestamp>.cfg."""
import sys
from datetime import datetime
from pathlib import Path

from netmiko import ConnectHandler

from devices import connection, load_routers


def main():
    script_dir = Path(__file__).resolve().parent
    backup_dir = script_dir / "backups"
    backup_dir.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")

    failed = False
    for name, info in load_routers(script_dir / "inventory.yaml").items():
        hostname = info["hostname"]
        try:
            with ConnectHandler(**connection(info)) as conn:
                config = conn.send_command("show running-config")
        except Exception as exc:
            # Keep going so that the reachable routers are still backed up
            reason = str(exc).strip().splitlines()
            print(f"[FAIL] {hostname} ({name}): cannot back up {info['host']} "
                  f"({reason[0] if reason else type(exc).__name__})")
            failed = True
            continue
        path = backup_dir / f"{hostname}-{stamp}.cfg"
        path.write_text(config + "\n", encoding="utf-8")
        print(f"[OK] {hostname} ({name}): saved {len(config.splitlines())} lines to backups/{path.name}")

    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
