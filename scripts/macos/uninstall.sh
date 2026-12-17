#!/usr/bin/env bash
# Stops OpenRGB Game of Life and removes the login item. The folder itself is left in place.
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
"$ROOT/scripts/macos/stop.sh"
rm -f "$HOME/Library/LaunchAgents/com.crew12tomoon.openrgb-game-of-life.plist"
echo "Uninstalled. Delete this folder to remove everything."
