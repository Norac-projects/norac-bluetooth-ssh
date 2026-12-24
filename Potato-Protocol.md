# The Spud-Proof Guide

*So easy a potato could follow it. No Linux experience assumed, nothing skipped.*

By the end of this you'll be able to type commands into your Raspberry Pi from your phone,
over Bluetooth, with no wifi and no cables.

---

## Before you start

You need:

- A Raspberry Pi (or similar board) running Raspberry Pi OS, DietPi, Armbian or Ubuntu
- A way to type commands on it **right now** — SSH, or a keyboard and monitor
- Bluetooth on the board (built into every Pi since the 3, or a USB dongle)
- An Android phone or iPhone

Yes, you need access to set it up. This is a spare key you cut *before* locking yourself
out.

---

## Step 1 — Put the files on the Pi

Copy `norac-bluetooth-ssh.tar.gz` across, then unpack it:

```bash
tar xzf norac-bluetooth-ssh.tar.gz
cd norac-bluetooth-ssh
```

Check it looks right:

```bash
ls
```

You want to see `run.sh`, `requirements.txt` and a folder called `src`. If you only see
loose `.py` files, the archive was unpacked wrong — start again, and don't download files
one at a time.

---

## Step 2 — Run it

```bash
./run.sh
```

One command. That's the whole interface.

It needs admin rights and will ask for your password to get them. That's the `sudo`
prompt — type your normal login password. Nothing appears as you type, not even dots.
That's deliberate, not a broken keyboard.

> **`bash: ./run.sh: Permission denied`?**
> Run `chmod +x run.sh` once, then try again.

---

## Step 3 — Let the setup wizard do its thing

First run drops straight into a five-step wizard.

**Step 1 of 5 — Dependencies.** It lists missing pieces and asks to install them. Say yes.
This needs internet (wifi or ethernet, just this once) and takes a minute or two.

**Step 2 of 5 — Name.** What your phone will call this device. Press Enter for
`norac-bt-ssh`, or pick your own.

> Keep it to **8 characters or fewer** if you care about iPhone/BLE showing the name. The
> Bluetooth advertising packet is tiny and the name is first to get squeezed out. Doesn't
> affect Android at all.

**Step 3 of 5 — Password.** This is what you'll type from your phone to get in. It's stored
scrambled (hashed), so nobody can read it off the SD card — but that also means **nobody
can recover it for you**, including you. Pick something you'll remember. You can reset it
later from the menu without knowing the old one.

**Step 4 of 5 — Discoverability.** Say **no**. Your Pi stays invisible until you
deliberately open a pairing window. Safer, and you'll open one in a moment anyway.

**Step 5 of 5 — Idle timeout.** How long an abandoned session waits before hanging up.
60 minutes is fine.

**Last question — the background service.** Say **yes**. This makes it start automatically
on boot and restart itself if it crashes. Without it, nothing runs and nothing works.

---

## Step 4 — Check it's alive

You're now at the main menu. Look at the top panel:

```
  service       ● running
  name          norac-bt-ssh
  transports    rfcomm, ble
```

**`● running` is what you want.**

- **`not installed`** — you said no to the service. Press `2`, then `1`.
- **`stopped`** — press `2`, then `1`.
- **`crashed`** — press `6`, then `2` to see the reason. Save that text, you'll want it if
  you ask for help.

---

## Step 5 — Pair your phone

Press `3`. It asks how many minutes to stay visible — 5 is plenty.

**Now, on your phone:** Settings → Bluetooth → look for `norac-bt-ssh` → tap it → confirm.

It should pair without asking for a PIN. That's normal and correct.

> Pairing only works while the window is open. That's on purpose — the rest of the time
> your Pi is invisible to strangers. Window expired? Press `3` again.

---

## Step 6 — Read this bit carefully

**Your phone will now show the device as paired, sitting there doing nothing. If you tap
"Connect" in Bluetooth settings, nothing will happen.**

This is not broken. Nothing is wrong.

Your phone's Bluetooth screen only knows how to connect headphones, speakers and keyboards.
There is no screen anywhere in Android or iOS for connecting to a *terminal*. It simply
isn't a thing the operating system does.

To get your shell, you need an **app**. That's where the password prompt shows up.

---

## Step 7 — Install a terminal app

**Android — the good one:** [RFTERM](https://github.com/hxxr/rfterm). Free, open source,
downloaded from GitHub rather than the Play Store. This is a proper terminal — arrow keys,
Ctrl+C, and `vim` and `nano` display correctly.

**Android — the easy one:** *Serial Bluetooth Terminal* by Kai Morich, on the Play Store.
Installs in one tap. But it's line-based, so full-screen programs like `htop` look like
scrambled nonsense. Great for `df -h`, bad for text editors.

**iPhone/iPad:** *nRF Connect* or *nRF Toolbox*, both free on the App Store. Apple doesn't
allow apps to use classic Bluetooth serial, so iPhones go the BLE route. Connect, then open
the UART service.

---

## Step 8 — Get your shell

Open the app. Find `norac-bt-ssh` in the paired devices list. Connect.

You'll see:

```
Norac Bluetooth SSH
password:
```

**There it is.** Type the password from Step 3, press Enter, then pick option `1` for a
shell.

You're in. Try `whoami` — it'll say `root`. You're controlling your Pi over Bluetooth.

---

## When you're actually locked out

The real test. Wifi's dead, SSH won't answer, and you need in:

1. Open your terminal app
2. Connect to `norac-bt-ssh`
3. Type your password
4. Press `1`
5. Fix whatever broke

No pairing needed — you did that already. It just works.

---

## When things go wrong

**"A session is already active."**
Only one shell at a time. If your phone dropped out mid-session the daemon now notices the
dead link and takes it back automatically — just reconnect. If it genuinely won't budge,
press `2` then `1` to restart the service.

**Phone can't find the Pi.**
The pairing window has probably closed. Press `3` to open a new one. Check `Status` too:
it'll say *why* it's hidden, in plain English.

**Connected, but no password prompt.**
You're probably in Bluetooth settings rather than a terminal app. Go back to Step 7.

**Adapter shows `AA:AA:AA:AA:AA:AA` in amber.**
Your Bluetooth adapter has no proper hardware address — common with cheap USB dongles.
Pairing will be unreliable until it's fixed or the dongle is replaced.

**Everything's confusing.**
Press `4` in the menu. The connection guide is printed on the device itself.

---

## Handy things to know

**Reset a forgotten password:** menu option `5`. You don't need the old one — you're
already root on the machine.

**Before reflashing your SD card:** option `7` saves your settings to a file. Restore it
afterwards and you won't need to redo any of this.

**Remove it completely:** option `9`. Takes the service, config and password with it.

**Something misbehaving?** Option `6` turns on debug logging and shows both the run logs
and the system journal.

---

*Part of Norac Projects. If a potato can do it, so can you.*
