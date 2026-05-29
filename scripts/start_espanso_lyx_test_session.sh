#!/usr/bin/env bash
# One-command startup for the espanso + LyX test session.
#
# Usage:
#   bash scripts/start_espanso_lyx_test_session.sh
#   bash scripts/start_espanso_lyx_test_session.sh --stop
#   bash scripts/start_espanso_lyx_test_session.sh --status
#
# What it does on start:
#   1) Starts user-owned ydotoold socket
#   2) Sets YDOTOOL_SOCKET for this process
#   3) Deploys espanso LyX test config and restarts espanso

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOCKET="${YDOTOOL_SOCKET:-/tmp/.ydotool_socket}"

show_status() {
  echo "=== ydotool status ==="
  if [[ -S "$SOCKET" ]]; then
    echo "Socket: $SOCKET"
    ls -l "$SOCKET" || true
  else
    echo "Socket not found: $SOCKET"
  fi
  pgrep -a ydotoold || echo "ydotoold is not running"
  echo

  echo "=== espanso status ==="
  if command -v espanso >/dev/null 2>&1; then
    espanso status 2>/dev/null || true
    espanso cmd enable 2>/dev/null || true
    echo
    echo "Loaded matches containing 'lyx':"
    espanso match list 2>/dev/null | rg -i lyx || echo "  (none)"
  else
    echo "espanso is not installed/in PATH"
  fi
}

start_session() {
  echo "=== keyd ordering check ==="
  if systemctl is-active --quiet keyd 2>/dev/null; then
    echo "keyd is active. espanso will be (re)started after it so it reads the"
    echo "'keyd virtual keyboard' device (keyd grabs the physical keyboard)."
  else
    echo "keyd is not active (espanso will read the physical keyboard directly)."
  fi
  echo

  echo "=== Starting ydotoold ==="
  bash "$ROOT/scripts/start_ydotoold.sh"
  export YDOTOOL_SOCKET="$SOCKET"
  echo "Using YDOTOOL_SOCKET=$YDOTOOL_SOCKET"
  echo

  echo "=== Deploying/restarting espanso LyX test ==="
  bash "$ROOT/scripts/espanso_lyx_deploy_test.sh"
  echo
  echo "=== Session ready ==="
  echo "Run your LyX hotstring test now."
  echo
  show_status
}

stop_session() {
  echo "=== Stopping ydotoold ==="
  bash "$ROOT/scripts/start_ydotoold.sh" --stop
  echo
  if command -v espanso >/dev/null 2>&1; then
    echo "=== Stopping espanso worker ==="
    espanso service stop 2>/dev/null || true
  fi
  echo "Stopped."
}

case "${1:-}" in
  "")
    start_session
    ;;
  --status)
    show_status
    ;;
  --stop)
    stop_session
    ;;
  --help|-h)
    sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'
    ;;
  *)
    echo "Unknown option: $1 (try --help)" >&2
    exit 1
    ;;
esac
