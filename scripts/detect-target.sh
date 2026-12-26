#!/usr/bin/env bash
# Decide which platform this job builds and print it: android, linux or windows.
#
# The editor marks a Windows job with a file "realot-target.txt" inside the game
# zip and sends it as an ordinary android job, so the deployed Cloudflare Worker
# (and its credentials) need no change.
set -uo pipefail
if [ "$TARGET" = "android" ]; then
  ZIP="$RUNNER_TEMP/detect.zip"
  if ! curl -fsSL -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/octet-stream" \
      "https://api.github.com/repos/$REPO/releases/assets/$INPUT_ASSET_ID" -o "$ZIP"; then
    echo "Could not download the game from GitHub." > "$RUNNER_TEMP/error.txt"
    exit 1
  fi
  marker=$(unzip -p "$ZIP" realot-target.txt 2>/dev/null | tr -d '[:space:]')
  rm -f "$ZIP"
  [ "$marker" = "windows" ] && TARGET=windows
fi
echo "$TARGET"
