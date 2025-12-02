#!/usr/bin/env bash
set -euo pipefail
APPDIR="$(cd "$(dirname "$0")" && pwd)"
cd "$APPDIR"

# venv sicherstellen
[ -d ".venv" ] || python3 -m venv .venv
source .venv/bin/activate
python -m pip -q install --upgrade pip >/dev/null
[ -f requirements.txt ] && pip -q install -r requirements.txt >/dev/null || true

# X11 erzwingen
export QT_QPA_PLATFORM="xcb"
exec python "$APPDIR/totp_gui.py"

