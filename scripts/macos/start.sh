#!/usr/bin/env bash
# Starts (or restarts) OpenRGB Game of Life in the background.
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PLIST="$HOME/Library/LaunchAgents/com.crew12tomoon.openrgb-game-of-life.plist"
if [ -f "$PLIST" ]; then
  launchctl unload "$PLIST" 2>/dev/null || true
  launchctl load "$PLIST"
else
  "$ROOT/scripts/macos/stop.sh"
  nohup "$ROOT/.venv/bin/python" "$ROOT/life.py" >> "$ROOT/life.log" 2>&1 &
fi
echo "Started. It waits for OpenRGB and the keyboard (wired mode) if they are not ready yet."
