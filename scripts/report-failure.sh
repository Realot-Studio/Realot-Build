#!/usr/bin/env bash
# Tell the editor WHY the build failed (friendly message if a step wrote one,
# otherwise the tail of the build log).
set -uo pipefail
msg=""
[ -s "$RUNNER_TEMP/error.txt" ] && msg=$(head -c 600 "$RUNNER_TEMP/error.txt")
if [ -z "$msg" ] && [ -s "$RUNNER_TEMP/build.log" ]; then
  msg=$(sed -E 's/\x1b\[[0-9;]*[A-Za-z]//g' "$RUNNER_TEMP/build.log" \
        | grep -E "error:|error\[|Error:|FAILED|What went wrong|Execution failed|not found|ERR!" | tail -n 6 | tr '\n' ' ' | head -c 700)
fi
[ -n "$msg" ] || msg="The build failed. Open the Actions tab of your build repo for the full log."
bash "$(dirname "$0")/report.sh" failed "Build failed." 100 "$msg"
