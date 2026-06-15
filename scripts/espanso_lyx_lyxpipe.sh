#!/usr/bin/env bash
# Write one full lyxpipe line to LyX server pipe (same as manual echo test).
#
#   bash espanso_lyx_lyxpipe.sh 'LYXCMD:bash:command-sequence:math-insert \sqrt{};'
#
# Override pipe path: LYXPIPE_IN=/path/to/lyxpipe.in

set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "usage: $0 'LYXCMD:bash:command-sequence:...'" >&2
  exit 2
fi

command="$1"
pipe="${LYXPIPE_IN:-$HOME/.lyx/lyxpipe.in}"

echo "$command" > "$pipe"
