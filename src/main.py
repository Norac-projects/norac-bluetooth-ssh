#!/usr/bin/env python3
import os
import sys

SRC = os.path.dirname(os.path.abspath(__file__))

if not os.path.isdir(os.path.join(SRC, "norac_bt_ssh")):
    sys.exit(
        "The norac_bt_ssh package is missing next to main.py.\n"
        f"Looked in: {SRC}\n"
        "Extract the whole project folder, don't copy files one by one."
    )

sys.path.insert(0, SRC)

from norac_bt_ssh.cli import main

if __name__ == "__main__":
    main()
