"""Backup running-config of every router to backups/<hostname>-<timestamp>.cfg."""
from datetime import datetime
from pathlib import Path

from netmiko import ConnectHandler

from devices import connection, load_routers


def main():
    backup_dir = Path(__file__).resolve().parent / "backups"
    backup_dir.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")

    for name, info in load_routers().items():
        hostname = info["hostname"]
        with ConnectHandler(**connection(info)) as conn:
            config = conn.send_command("show running-config")
        path = backup_dir / f"{hostname}-{stamp}.cfg"
        path.write_text(config + "\n", encoding="utf-8")
        print(f"[OK] {hostname} ({name}): saved {len(config.splitlines())} lines to backups/{path.name}")


if __name__ == "__main__":
    main()
