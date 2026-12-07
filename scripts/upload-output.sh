#!/usr/bin/env bash
# usage: upload-output.sh <file> <asset-name> <mime-type>
set -euo pipefail
curl -fsS -X POST \
  -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/vnd.github+json" \
  -H "Content-Type: $3" \
  --data-binary @"$1" \
  "https://uploads.github.com/repos/$REPO/releases/$RELEASE_ID/assets?name=$2" >/dev/null
echo "Uploaded $2 ($(du -h "$1" | cut -f1))."
