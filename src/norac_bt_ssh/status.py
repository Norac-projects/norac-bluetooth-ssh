import json
import os
import socket
import subprocess
import time

from .paths import RUN_DIR, STATE_FILE, SERVICE_NAME
from datetime import datetime

from .paths import SECRET_FILE
from .net import has_network

BOGUS_ADDRESSES = {"00:00:00:00:00:00", "AA:AA:AA:AA:AA:AA", "FF:FF:FF:FF:FF:FF"}


def write_state(state: dict):
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    state["updated"] = int(time.time())
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state))
    os.replace(tmp, STATE_FILE)


def read_state() -> dict | None:
    try:
        return json.loads(STATE_FILE.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def service_active() -> bool:
    result = subprocess.run(
        ["systemctl", "is-active", SERVICE_NAME],
        capture_output=True, text=True,
    )
    return result.stdout.strip() == "active"


def report() -> str:
    lines = [f"host: {socket.gethostname()}"]
    from .service import state as service_state
    lines.append(f"service: {service_state()}")

    state = read_state()
    if state:
        transports = ", ".join(state.get("transports", [])) or "none"
        lines.append(f"transports: {transports}")
        lines.append(f"device name: {state.get('device_name', '?')}")
        lines.append(f"adapter: {state.get('address', '?')}")
        lines.append(f"rfcomm channel: {state.get('rfcomm_channel', '?')}")
        lines.append(f"discoverable: {discoverable_reason(state)}")
        lines.append(f"session: {'active' if state.get('session') else 'idle'}")
    else:
        lines.append("transports: unknown (daemon not reporting)")

    lines.append(f"password: {password_summary()}")
    lines.append(f"network: {'up' if has_network() else 'down'}")
    return "\n".join(lines)


def snapshot() -> str:
    load = os.getloadavg()
    lines = [
        f"time: {time.strftime('%H:%M:%S')}",
        f"host: {socket.gethostname()}",
        f"uptime: {_uptime()}",
        f"load: {load[0]:.2f} {load[1]:.2f} {load[2]:.2f}",
        f"network: {'up' if has_network() else 'down'}",
        f"mem: {_mem()}",
        "",
    ]
    return "\r\n".join(lines) + "\r\n"


def _uptime() -> str:
    try:
        seconds = float(open("/proc/uptime").read().split()[0])
    except OSError:
        return "?"
    hours, rem = divmod(int(seconds), 3600)
    minutes = rem // 60
    return f"{hours}h {minutes}m"


def _mem() -> str:
    try:
        info = {}
        for line in open("/proc/meminfo"):
            key, value, *_ = line.split()
            info[key.rstrip(":")] = int(value)
    except OSError:
        return "?"
    total = info.get("MemTotal", 0) // 1024
    avail = info.get("MemAvailable", 0) // 1024
    return f"{total - avail}/{total} MB used"


def discoverable_reason(state: dict) -> str:
    """Explains the current visibility so 'hidden' is never a mystery."""
    left = state.get("pairing_seconds_left", 0)
    if state.get("discoverable"):
        if left:
            return f"yes, {left // 60}m {left % 60}s of pairing window left"
        return "yes"
    if state.get("network"):
        return "no (network is up, open a pairing window to make it visible)"
    return "no (open a pairing window to make it visible)"


def password_summary() -> str:
    """The password is stored as a one-way bcrypt hash, so it can be described
    but never displayed."""
    if not SECRET_FILE.exists() or SECRET_FILE.stat().st_size == 0:
        return "not set - run setup"
    changed = datetime.fromtimestamp(SECRET_FILE.stat().st_mtime)
    return f"set, last changed {changed:%Y-%m-%d %H:%M}"
