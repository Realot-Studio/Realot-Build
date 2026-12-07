#!/usr/bin/env bash
# Write a progress line into the job's draft release body. The Worker reads it
# and shows it in the editor.   usage: report.sh <status> <message> [progress] [error]
set -uo pipefail
status="$1"; message="$2"; progress="${3:-0}"; error="${4:-}"
inner=$(jq -cn --arg s "$status" --arg m "$message" --argjson p "$progress" --arg e "$error" --arg t "${TARGET:-}" \
  '{target:$t,status:$s,message:$m,progress:$p} + (if $e != "" then {error:$e} else {} end)')
curl -fsS -X PATCH \
  -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/vnd.github+json" \
  "https://api.github.com/repos/$REPO/releases/$RELEASE_ID" \
  -d "$(jq -cn --arg b "$inner" '{body:$b}')" >/dev/null || echo "(progress update skipped)"
exit 0
