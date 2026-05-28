#!/usr/bin/env bash
# Deploy and test Hawck space-leader + espanso integration.
#
# Prerequisites:
#   - Hawck installed (bash scripts/hawck_install.sh)
#   - espanso-wayland running (bash scripts/espanso_lyx_test.sh)
#   - Logged out/in after hawck-user-setup (hawck-input-share group)
#
# Usage:
#   bash scripts/hawck_space_leader_test.sh          # deploy + instructions
#   bash scripts/hawck_space_leader_test.sh --start  # also start daemons
#   bash scripts/hawck_space_leader_test.sh --stop   # disable test script

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HWK_SRC="$ROOT/hawck/space_leader_espanso.hwk"
HWK_NAME="space_leader_espanso.hwk"
LOCAL_SHARE="${XDG_DATA_HOME:-$HOME/.local/share}"
HWK_DEST="$LOCAL_SHARE/hawck/scripts/$HWK_NAME"
CFG="$LOCAL_SHARE/hawck/cfg.lua"
ESPANSO_MATCH="$HOME/.config/espanso/match/lyx-test.yml"
ESPANSO_TEMPLATE="$ROOT/espanso-lyx-test.yml"

start_daemons=false
stop_only=false

for arg in "$@"; do
  case "$arg" in
    --start) start_daemons=true ;;
    --stop) stop_only=true ;;
    -h|--help)
      sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "Unknown option: $arg (try --help)" >&2
      exit 1
      ;;
  esac
done

if [[ ! -f "$HWK_SRC" ]]; then
  echo "Missing $HWK_SRC" >&2
  exit 1
fi

if [[ "$stop_only" == true ]]; then
  chmod -x "$HWK_DEST" 2>/dev/null || true
  espanso cmd disable 2>/dev/null || true
  echo "Disabled $HWK_NAME (chmod -x). espanso disabled."
  echo "Stop macro daemon manually if needed: pkill hawck-macrod"
  exit 0
fi

echo "=== Hawck space-leader + espanso test ==="

if ! command -v hawck-add >/dev/null 2>&1; then
  echo "hawck-add not found. Run: bash scripts/hawck_install.sh" >&2
  exit 1
fi

if ! command -v espanso >/dev/null 2>&1; then
  echo "espanso not found. Run: bash scripts/espanso_lyx_test.sh" >&2
  exit 1
fi

mkdir -p "$LOCAL_SHARE/hawck/scripts"
cp "$HWK_SRC" "$HWK_DEST"
chmod +x "$HWK_DEST"
echo "Installed $HWK_DEST"

if [[ ! -f "$CFG" ]]; then
  mkdir -p "$(dirname "$CFG")"
  echo 'keymap = "us",' > "$CFG"
  echo "Created $CFG with keymap = \"us\" (edit if needed)."
elif ! grep -q 'keymap' "$CFG"; then
  echo 'keymap = "us",' >> "$CFG"
  echo "Appended keymap = \"us\" to $CFG"
fi

echo "Whitelisting keys from script..."
hawck-add "$HWK_DEST"

if [[ ! -f "$ESPANSO_MATCH" ]]; then
  mkdir -p "$(dirname "$ESPANSO_MATCH")"
  cp "$ESPANSO_TEMPLATE" "$ESPANSO_MATCH"
  echo "Installed espanso matches -> $ESPANSO_MATCH"
else
  echo "Espanso match file exists: $ESPANSO_MATCH (ensure :e and :eq triggers present)"
fi

# Start with espanso disabled; Hawck enables it only while Space is held.
espanso cmd disable 2>/dev/null || true

if [[ "$start_daemons" == true ]]; then
  echo "Starting hawck-inputd (if needed)..."
  sudo systemctl start hawck-inputd 2>/dev/null || true
  if ! pgrep -x hawck-macrod >/dev/null; then
    echo "Starting hawck-macrod in background..."
    hawck-macrod &
    disown || true
    sleep 0.5
  fi
  if ! espanso status 2>/dev/null | grep -qi running; then
    echo "Starting espanso-wayland..."
    espanso-wayland start --unmanaged &
    disown || true
    sleep 0.5
  fi
  espanso cmd disable 2>/dev/null || true
fi

cat <<'EOF'

=== Test procedure ===

1) Ensure daemons are running:
     sudo systemctl status hawck-inputd
     pgrep -a hawck-macrod
     espanso status

   If not:
     sudo systemctl start hawck-inputd
     hawck-macrod &
     espanso-wayland start --unmanaged &
     espanso cmd disable

2) Focus LyX (or any text field).

3) Space tap (down + up, no letters):
     -> notification "Space UP -> normal space"
     -> one space character in the document
     -> espanso off again

4) Hold Space, type e, release Space:
     -> notification "hotstring e -> \ensuremath{}"
     -> \ensuremath{} pasted (espanso :e match)

5) Hold Space, type eq, release Space:
     -> \equiv pasted (espanso :eq match)

6) Hold Space, type xyz, release Space:
     -> xyz kept (unknown sequence), no trailing space

Notes:
  - While Space is held, espanso is ON (so :triggers could expand if typed fully).
  - While Space is NOT held, espanso is OFF (normal typing unaffected).
  - Panic: ESC then Space (Hawck disables all scripts).
  - Stop test: bash scripts/hawck_space_leader_test.sh --stop

EOF

echo "Done."
