# Third-party notices

Everything this project depends on is permissively licensed and compatible with
distributing it under MIT.

## Python packages

### dbus-fast
- **Licence:** MIT
- **Source:** https://github.com/bluetooth-devices/dbus-fast
- **Used for:** all BlueZ communication — profile registration, the GATT server,
  LE advertising and the pairing agent.

### bcrypt
- **Licence:** Apache License 2.0
- **Source:** https://github.com/pyca/bcrypt
- **Used for:** hashing the access password.
- Installed from Debian's `python3-bcrypt` package where available, otherwise pip.

## System packages

Installed through `apt` on first run, not bundled or redistributed here.

### BlueZ
- **Licence:** GPL-2.0-or-later (daemon and tools), LGPL-2.1-or-later (libraries)
- **Source:** https://github.com/bluez/bluez
- **Used for:** the Bluetooth stack itself.
- **Why this is fine:** the project talks to `bluetoothd` over its D-Bus interface as a
  separate process. It does not link against, include, or derive from BlueZ code, so the
  GPL does not reach this project. This is the same arrangement as any program that calls
  a system service.

### D-Bus
- **Licence:** AFL-2.1 or GPL-2.0-or-later (dual licensed)
- **Source:** https://gitlab.freedesktop.org/dbus/dbus
- **Used for:** the message bus BlueZ is reached over. Same separate-process reasoning as
  above.

## Deliberately avoided

### PyBluez
- **Licence:** GPL-2.0
- **Why not:** it's the obvious choice for Bluetooth in Python, but it's a library this
  project would import directly, which would force the whole project to GPL. Classic
  RFCOMM is handled with `socket.AF_BLUETOOTH` from the standard library instead, and
  service registration goes through BlueZ's D-Bus API.

### dbus-python
- **Licence:** historically AFL/GPL dual licensed
- **Why not:** murkier than it needs to be for a bundled dependency, and it needs
  compilation. `dbus-fast` is cleanly MIT and pure Python.

## Standard library

Python itself is under the PSF License Agreement, which permits redistribution. The
Bluetooth socket support (`socket.AF_BLUETOOTH`, `BTPROTO_RFCOMM`), `pty`, `asyncio` and
everything else come from there.

## Conventions used, not code

### Nordic UART Service (NUS)
The BLE transport follows Nordic Semiconductor's UART service UUID convention, which is the
de facto standard for serial-over-BLE and is what client apps expect to find. These are
published interface identifiers, not licensed material — no Nordic code is used.
