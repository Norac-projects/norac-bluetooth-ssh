# Norac Bluetooth SSH

**Locked out of your Raspberry Pi? No Wi-Fi, no problem.** Get an interactive shell over Bluetooth, straight from your phone. No router, network connection, keyboard, or HDMI cable required. 🥔

You moved your Pi to a new place and it is still looking for the old Wi-Fi. You edited a network config, saved it, and watched your SSH session disappear. Maybe the router changed its mind about the Pi's IP address.

The board is still there, happily blinking away. It just refuses to talk to you.

Usually, this is where you go looking for a keyboard, a screen, or an SD-card reader. Not anymore. Pair your phone once, open a terminal app, and you have another way in.

```text
 ███╗   ██╗ ██████╗ ██████╗  █████╗  ██████╗
 ████╗  ██║██╔═══██╗██╔══██╗██╔══██╗██╔════╝
 ██╔██╗ ██║██║   ██║██████╔╝███████║██║
 ██║╚██╗██║██║   ██║██╔══██╗██╔══██║██║
 ██║ ╚████║╚██████╗██║  ██║██║  ██║╚██████╗
 ╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝ ╚═════╝
              · Bluetooth SSH ·
```

---

## What it actually does

Norac Bluetooth SSH gives you a **real interactive shell**, not a box that sends commands and prints their output. It creates a live pseudo-terminal (PTY) on the Pi and bridges it to your Bluetooth connection.

That means normal terminal behaviour is there: interactive commands, arrow keys, Ctrl+C, tab completion, and full-screen tools such as `vim` and `htop`.

The service runs in the background under `systemd`, ready for the day your network decides to become a potato.

> **A small but important distinction:** the project provides a shell over Bluetooth. It does not require a Wi-Fi connection or act as a conventional network-based SSH server.

## Features

- **Two Bluetooth transports.** Classic Bluetooth RFCOMM/SPP for Android and computers, plus BLE GATT using the Nordic UART convention for iPhone and iPad.
- **One authenticated shell.** Both transports lead to the same password-protected terminal.
- **Password protection.** Passwords are stored as bcrypt hashes, not plaintext. Failed attempts trigger exponential backoff to make repeated guessing slower.
- **Optional device allow-list.** Add a MAC-address allow-list for another layer of access control.
- **Pairing only when you ask for it.** The device is not discoverable by default. Open a time-limited pairing window, pair your device, and let the window close automatically.
- **Quiet reconnects.** Previously paired devices can reconnect without opening a new discovery window, but they still have to pass the password check.
- **Network-aware behaviour.** When the Pi already has a working network connection, the service stops advertising for new pairings. This is a fallback route, not another Bluetooth beacon shouting into the void.
- **A simple management menu.** Setup, service control, pairing, password changes, logs, backups, and uninstall are handled from one launcher.
- **Debian-based systems.** Raspberry Pi OS, DietPi, Armbian, and Ubuntu are supported environments, provided the requirements below are met.

## Getting started

Clone the repository and launch the setup menu:

```bash
git clone https://github.com/Norac-projects/norac-bluetooth-ssh.git
cd norac-bluetooth-ssh
./run.sh
```

The launcher requests `sudo` when needed, installs the required dependencies, and guides you through the initial setup.

After setup, run `./run.sh` again whenever you want to manage the service.

## Requirements

- Python **3.13**
- A Debian-based Linux distribution with `apt` and `systemd`
- A working Bluetooth adapter (built-in or USB)
- Root privileges for installation, Bluetooth configuration, and service management

Dependencies are installed by the launcher during the first setup.

## Connecting from your phone or computer

Here is the bit that catches people out: **pairing is not the same as opening a serial connection.** Your phone's normal Bluetooth settings screen does not provide a terminal for RFCOMM or BLE UART. Tapping *Connect* there will not open a shell, and that is expected.

You need a terminal or Bluetooth UART app. The password prompt appears inside that app.

| Platform | App / tool | Notes |
| --- | --- | --- |
| Android | [RFTERM](https://github.com/hxxr/rfterm) | Recommended for a proper interactive terminal, including control keys and full-screen programs. |
| Android | Serial Bluetooth Terminal | A simpler option. It is more line-oriented, so full-screen terminal programs may not display correctly. |
| iPhone / iPad | nRF Connect or nRF Toolbox | Connect over BLE and open the Nordic UART service. |
| Linux / macOS | `rfcomm` and `screen` | Connect to the RFCOMM channel, then open the serial device in a terminal. |

Example on Linux (replace `<mac>` with the Bluetooth address of your Pi):

```bash
sudo rfcomm connect /dev/rfcomm0 <mac> 22
```

In another terminal:

```bash
screen /dev/rfcomm0
```

The connection details, including the relevant Bluetooth identifiers and channel, are also shown by **menu option 4 — How to connect**.

## The management menu

Run `./run.sh` to open the menu. It provides these options:

| Option | Action | What it does |
| --- | --- | --- |
| `1` | Status | Shows what the daemon and Bluetooth transports are doing. |
| `2` | Service | Starts, stops, or restarts the service. |
| `3` | Pair a device | Opens a temporary discovery window. |
| `4` | How to connect | Shows client app guidance and Bluetooth connection details. |
| `5` | Password | Changes the shell access password. |
| `6` | Logs | Opens diagnostics and debug options. |
| `7` | Backup | Saves or restores settings. |
| `8` | Setup | Runs the setup wizard again. |
| `9` | Uninstall | Removes the installation. |
| `a` | About | Displays project information. |

The status panel reports the service state, Bluetooth adapter address, active transports, discoverability, remaining pairing-window time, and whether a shell session is active.

## Under the hood

The project talks to **BlueZ** through its D-Bus API. That covers Bluetooth profile registration, the BLE GATT server, LE advertising, and the pairing agent.

Shell sessions are created with Python's `pty.fork()`. The PTY is bridged to the Bluetooth connection, which is what makes this feel like a proper terminal rather than a stream of text.

The Bluetooth transports start independently. If BLE advertising fails on an adapter with tight advertising-name limits, classic Bluetooth can continue running; the daemon logs the problem instead of taking the whole service down.

The implementation avoids deprecated `sdptool` usage and does not depend on PyBluez.

## Project files

```text
norac-bluetooth-ssh/
├── src/                    # Python implementation
├── requirements.txt        # Python dependencies
├── run.sh                  # Setup and management launcher
├── Potato-Protocol.md      # Protocol documentation
├── THIRD-PARTY-NOTICES.md  # Dependency licence notices
├── LICENSE                 # MIT licence
└── README.md
```

For details about the Bluetooth protocol, see [Potato-Protocol.md](Potato-Protocol.md).

## Licence

This project is released under the **MIT License**. See [LICENSE](LICENSE) for the full text.

Dependency licence information is documented in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

---

Part of **Norac Projects**.
