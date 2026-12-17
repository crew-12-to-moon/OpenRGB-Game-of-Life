#!/usr/bin/env bash
# Installs OpenRGB Game of Life for the current user and starts it at login (LaunchAgent).
# Usage: ./scripts/macos/install.sh [--device "Kreo Swarm"] [--no-autostart]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
DEVICE=""
AUTOSTART=1
while [ $# -gt 0 ]; do
  case "$1" in
    --device) DEVICE="$2"; shift 2 ;;
    --no-autostart) AUTOSTART=0; shift ;;
    *) echo "unknown option $1"; exit 1 ;;
  esac
done

command -v python3 >/dev/null || { echo "python3 not found. Install it: brew install python"; exit 1; }
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' || { echo "Python 3.8+ needed"; exit 1; }
[ -d /Applications/OpenRGB.app ] || echo "Note: OpenRGB not found in /Applications. Download it from https://openrgb.org"

[ -d .venv ] || python3 -m venv .venv
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -r requirements.txt

if [ ! -f config.json ]; then
  .venv/bin/python - "$DEVICE" <<'EOF'
import json, sys
cfg = json.load(open("config.example.json"))
cfg["device"] = sys.argv[1]
json.dump(cfg, open("config.json", "w"), indent=2)
EOF
  echo "Created config.json (device: '$DEVICE')"
fi

LABEL="com.crew12tomoon.openrgb-game-of-life"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
if [ "$AUTOSTART" = 1 ]; then
  mkdir -p "$HOME/Library/LaunchAgents"
  cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array>
    <string>$ROOT/.venv/bin/python</string>
    <string>$ROOT/life.py</string>
  </array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>$ROOT/life.log</string>
  <key>StandardErrorPath</key><string>$ROOT/life.log</string>
</dict>
</plist>
EOF
  launchctl unload "$PLIST" 2>/dev/null || true
  launchctl load "$PLIST"
  echo "Autostart enabled and started: $PLIST"
else
  "$ROOT/scripts/macos/start.sh"
fi

cat <<EOF

One more step on macOS: allow key presses to reach the program.
  System Settings > Privacy & Security > Input Monitoring  -> add and enable:
    $ROOT/.venv/bin/python   (press Cmd+Shift+G in the file picker to paste the path)
  Then run: ./scripts/macos/start.sh
Log: $ROOT/life.log
EOF
