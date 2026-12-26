#!/usr/bin/env bash
# Download the game zip from the draft release, validate it, unpack to ./_game
set -euo pipefail
ZIP="$RUNNER_TEMP/game.zip"
fail() { echo "$1" > "$RUNNER_TEMP/error.txt"; echo "::error::$1"; exit 1; }

curl -fsSL -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/octet-stream" \
  "https://api.github.com/repos/$REPO/releases/assets/$INPUT_ASSET_ID" -o "$ZIP" \
  || fail "Could not download the game from GitHub."

unzip -tq "$ZIP" >/dev/null 2>&1 || fail "The uploaded file is not a valid ZIP."

LIST=$(unzip -Z1 "$ZIP" | tr -d '\r')
echo "$LIST" | grep -Eq '(^/|(^|/)\.\.(/|$))' && fail "The ZIP contains unsafe file paths."
echo "$LIST" | grep -qx 'index.html' || fail "The ZIP has no index.html at its root. Export the game as HTML5/PWA and upload that ZIP."

# Refuse zip bombs (> 800 MB unpacked).
BYTES=$(unzip -Zt "$ZIP" | awk '{print $3}')
[ "${BYTES:-0}" -le 838860800 ] || fail "The game is too large once unpacked (limit 800 MB)."

rm -rf _game && mkdir _game
unzip -q "$ZIP" -d _game
rm -f "$ZIP"
echo "Unpacked $(find _game -type f | wc -l) files."
