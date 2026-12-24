#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$(readlink -f "$0")")"

if [ "$(id -u)" -ne 0 ]; then
    exec sudo -- "$0" "$@"
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo "python3 is missing. Install it with: apt-get install -y python3"
    exit 1
fi

exec python3 src/main.py "$@"
