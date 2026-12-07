#!/usr/bin/env bash
# Delete the uploaded game zip from GitHub as soon as it has been read.
# Safe to run more than once.
curl -sS -o /dev/null -X DELETE \
  -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/vnd.github+json" \
  "https://api.github.com/repos/$REPO/releases/assets/$INPUT_ASSET_ID" || true
exit 0
