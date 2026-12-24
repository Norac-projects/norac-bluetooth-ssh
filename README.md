# Norac Bluetooth SSH

**Locked out of your Raspberry Pi? Get a real shell over Bluetooth. No network required.**

You moved the Pi to a new flat and it's still hunting for the old wifi. You fat-fingered
a netplan file over SSH and watched the connection die mid-save. The router handed out a
different subnet and now nothing answers on the old address.

The board is sitting right there, blinking away, perfectly healthy — and completely
unreachable. So you go dig out a keyboard and an HDMI cable, or you pull the SD card.

Not anymore. Pair your phone once, and you have a way in from across the room.

```
 ███╗   ██╗ ██████╗ ██████╗  █████╗  ██████╗
 ████╗  ██║██╔═══██╗██╔══██╗██╔══██╗██╔════╝
 ██╔██╗ ██║██║   ██║██████╔╝███████║██║
 ██║╚██╗██║██║   ██║██╔══██╗██╔══██║██║
 ██║ ╚████║╚██████╔╝██║  ██║██║  ██║╚██████╗
 ╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝ ╚═════╝
              · Bluetooth SSH ·
```

---

## What it actually gives you

A **real interactive shell**. Not a command-sending box that echoes results back — an
honest PTY with a live bash session on the other end. `vim` works. `htop` works. Ctrl+C
kills the thing you wanted it to kill. Tab completion completes.

It runs as a systemd service, sits quietly in the background, and waits for the day you
need it.

## Features

**Two Bluetooth transports at once.** Classic RFCOMM/SPP for Android and laptops, because
it's fast and it just works. A BLE GATT service using the Nordic UART convention for
iPhones, because Apple doesn't let apps touch classic serial. Both land in the same
authenticated shell.

**Password protected.** Stored as a bcrypt hash, never plaintext. Failed attempts get
exponential backoff instead of a flat lockout, so a guesser slows to a crawl while you
still get in on the second try after a typo. Optional MAC allow-list on top.

**Quiet by default.** The device isn't discoverable unless you say so. Open a time-limited
pairing window, add your phone, and it closes itself. Paired devices reconnect silently
afterwards — still through the password challenge.

**Knows when it isn't needed.** If the box already has a working network, it stops
advertising itself for new pairings. This is a fallback tool. It behaves like one.

**Runs everywhere Debian runs.** Raspberry Pi OS, DietPi, Armbian, Ubuntu. Config lives in
plain files under `/etc`, so behaviour is identical across all of them. No distro-specific
GUI settings tools, no surprises.

**One command, one menu.** `./run.sh` and everything is a numbered option. First run walks
you through setup. After that it's a live status panel and nine choices.

## Getting started

```bash
tar xzf norac-bluetooth-ssh.tar.gz
cd norac-bluetooth-ssh
./run.sh
```

That's it. It asks for `sudo` itself, installs what it needs, and walks you through the
rest. Full hand-holding version in the [Spud-Proof Guide](SPUD_PROOF_GUIDE.md).

## Connecting from your phone

**Pairing is not connecting.** This trips up everyone, so it's worth saying plainly: your
phone's Bluetooth settings screen can only connect audio and keyboard devices. There is no
system screen anywhere in Android or iOS for a serial connection. Tapping *Connect* there
does nothing at all, and that's normal.

You need a terminal app. The password prompt appears inside it.

| Platform | App | Notes |
|---|---|---|
| Android | [RFTERM](https://github.com/hxxr/rfterm) | Best experience. Real terminal emulation, arrow keys, Ctrl, vim and nano all behave. |
| Android | Serial Bluetooth Terminal | Easier to install, but line-oriented, so full-screen programs look wrong. |
| iPhone / iPad | nRF Connect, nRF Toolbox | Goes over BLE. Connect, then open the UART service. |
| Linux / macOS | `rfcomm` + `screen` | `sudo rfcomm connect /dev/rfcomm0 <mac> 22` then `screen /dev/rfcomm0` |

Menu option **4** prints all of this on the device itself, along with the UUIDs and channel
number if an app ever asks.

## What's in the menu

```
  1  Status          what the daemon is doing
  2  Service         start, stop or restart it
  3  Pair a device   open a discovery window
  4  How to connect  which app to use, and why
  5  Password        change the access password
  6  Logs            diagnostics and debug mode
  7  Backup          save or restore settings
  8  Setup           run the wizard again
  9  Uninstall       remove everything
  a  About
```

The status panel updates live: service state, adapter MAC, which transports came up,
whether it's currently discoverable and how long is left on the pairing window, and whether
a session is active.

## Under the hood

Talks to **BlueZ over its D-Bus API** — profile registration, GATT server, LE
advertising, and a pairing agent. No `sdptool`, which has been deprecated for years. No
PyBluez, which is GPL and would have poisoned the licence.

Shell sessions come from `pty.fork()` with I/O bridged to the Bluetooth link, which is why
full-screen programs work properly.

Each transport starts independently. If BLE advertising fails — and on adapters with short
name budgets it sometimes does — classic Bluetooth keeps running and the daemon logs why
instead of falling over.

## Requirements

- Python 3.13
- A Debian-based distro with `apt` and systemd
- A Bluetooth adapter, built-in or USB
- Root, because it spawns shells and manages system services

Dependencies install themselves on first run.

## Language breakdown

| Language | Lines | Share |
|---|---|---|
| Python | 2,669 | 99.4% |
| Shell | 15 | 0.6% |

27 Python modules, one small shell launcher.

## Licence

MIT. See [LICENSE](LICENSE).

Dependencies were chosen so this stays true — every one is permissively licensed. See
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) for the details.

---

Part of **Norac Projects**.
