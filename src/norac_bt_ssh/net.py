from pathlib import Path

ROUTE_TABLE = Path("/proc/net/route")


def has_network() -> bool:
    """True when a default route exists on a non-loopback interface."""
    try:
        lines = ROUTE_TABLE.read_text().splitlines()[1:]
    except OSError:
        return False
    for line in lines:
        fields = line.split()
        if len(fields) < 3:
            continue
        iface, destination = fields[0], fields[1]
        if iface != "lo" and destination == "00000000":
            return True
    return False
