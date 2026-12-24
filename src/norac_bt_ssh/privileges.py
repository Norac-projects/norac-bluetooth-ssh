import os
import sys


def require_root():
    if os.geteuid() != 0:
        sys.exit("This needs root. Run it again with sudo.")
