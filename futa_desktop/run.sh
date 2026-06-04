#!/usr/bin/env bash
# Launcher script for FUTA Voice Studio (dev mode).
# Usage: ./futa_desktop/run.sh
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/.." && pwd)"
exec "$REPO/.venv/bin/python" "$HERE/app.py" "$@"
