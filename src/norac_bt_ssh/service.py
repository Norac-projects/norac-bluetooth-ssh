import os
import subprocess
import sys
from pathlib import Path

from .paths import SERVICE_FILE, SERVICE_NAME

UNIT_TEMPLATE = """[Unit]
Description=Norac Bluetooth SSH fallback shell
After=bluetooth.target dbus.service
Wants=bluetooth.target

[Service]
Type=simple
ExecStart={exec_start}
WorkingDirectory={workdir}
Restart=on-failure
RestartSec=3
User=root

[Install]
WantedBy=multi-user.target
"""


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _exec_start() -> str:
    return f"{sys.executable} {project_root() / 'src' / 'main.py'} run"


def install():
    SERVICE_FILE.write_text(
        UNIT_TEMPLATE.format(exec_start=_exec_start(), workdir=project_root())
    )
    os.chmod(SERVICE_FILE, 0o644)
    subprocess.run(["systemctl", "daemon-reload"], check=True)
    subprocess.run(["systemctl", "enable", SERVICE_NAME], check=True)
    subprocess.run(["systemctl", "restart", SERVICE_NAME], check=True)


def uninstall():
    subprocess.run(["systemctl", "disable", "--now", SERVICE_NAME], check=False)
    if SERVICE_FILE.exists():
        SERVICE_FILE.unlink()
    subprocess.run(["systemctl", "daemon-reload"], check=False)


def stop():
    subprocess.run(["systemctl", "stop", SERVICE_NAME], check=False)


def state() -> str:
    """One of: missing, running, failed, stopped."""
    if not SERVICE_FILE.exists():
        return "missing"
    active = subprocess.run(
        ["systemctl", "is-active", SERVICE_NAME], capture_output=True, text=True
    ).stdout.strip()
    if active == "active":
        return "running"
    if active == "failed":
        return "failed"
    return "stopped"


def recent_logs(lines: int = 25) -> str:
    result = subprocess.run(
        ["journalctl", "-u", SERVICE_NAME, "-n", str(lines), "--no-pager"],
        capture_output=True, text=True,
    )
    return (result.stdout or result.stderr).strip()
