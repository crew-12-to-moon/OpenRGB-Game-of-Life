#!/usr/bin/env bash
# Stops OpenRGB Game of Life (OpenRGB itself keeps running).
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PLIST="$HOME/Library/LaunchAgents/com.crew12tomoon.openrgb-game-of-life.plist"
[ -f "$PLIST" ] && launchctl unload "$PLIST" 2>/dev/null
pkill -f "$ROOT/life.py" 2>/dev/null || true
