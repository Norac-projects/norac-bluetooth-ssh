from pathlib import Path

CONFIG_DIR = Path("/etc/norac-bt-ssh")
CONFIG_FILE = CONFIG_DIR / "config.json"
SECRET_FILE = CONFIG_DIR / "secret"
ALLOWLIST_FILE = CONFIG_DIR / "allowlist"

LOG_DIR = Path("/var/log/norac-bt-ssh")

RUN_DIR = Path("/run/norac-bt-ssh")
STATE_FILE = RUN_DIR / "state.json"
CONTROL_SOCKET = RUN_DIR / "control.sock"

SERVICE_NAME = "norac-bt-ssh.service"
SERVICE_FILE = Path("/etc/systemd/system") / SERVICE_NAME
