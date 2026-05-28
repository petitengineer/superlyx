#!/usr/bin/env bash
# Start ydotoold with a user-owned socket (Fedora / Wayland).
#
# Do NOT run ydotoold under sudo if you want ydotool to work as your user:
# the socket often stays root:root and you get "Permission denied".
#
# Prerequisites: sudo dnf install ydotool; user in group "input"; log out/in after usermod.
#
# Usage:
#   ./scripts/start_ydotoold.sh          # start daemon + test
#   ./scripts/start_ydotoold.sh --stop   # stop daemon, remove socket
#   source <(./scripts/start_ydotoold.sh --env-only)   # print export for current shell

set -euo pipefail

SOCKET="${YDOTOOL_SOCKET:-/tmp/.ydotool_socket}"
UID_NUM="$(id -u)"
GID_NUM="$(id -g)"

stop_daemon() {
  if systemctl is-active --quiet ydotool 2>/dev/null; then
    sudo systemctl stop ydotool 2>/dev/null || true
  fi
  pkill -x ydotoold 2>/dev/null || true
  sleep 0.2
  rm -f "$SOCKET" 2>/dev/null || sudo rm -f "$SOCKET" 2>/dev/null || true
}

start_as_user() {
  if ! groups | grep -qw input; then
    echo "You are not in the 'input' group (needed for /dev/uinput)." >&2
    echo "  sudo usermod -aG input \"\$USER\"   # then log out and back in" >&2
    echo "Or run:  sg input -c '$0'" >&2
    exit 1
  fi
  if [[ "$(id -u)" -eq 0 ]]; then
    echo "Run this script as your normal user, not root." >&2
    exit 1
  fi
  stop_daemon
  ydotoold --socket-path="$SOCKET" --socket-own="${UID_NUM}:${GID_NUM}" &
  local pid=$!
  for _ in $(seq 1 30); do
    if [[ -S "$SOCKET" ]]; then
      local owner
      owner="$(stat -c '%u:%g' "$SOCKET")"
      if [[ "$owner" == "${UID_NUM}:${GID_NUM}" ]]; then
        echo "ydotoold running (pid $pid), socket $SOCKET owned by you."
        return 0
      fi
      echo "Socket exists but owner is $owner (expected ${UID_NUM}:${GID_NUM})." >&2
      sudo chown "${UID_NUM}:${GID_NUM}" "$SOCKET" 2>/dev/null || true
      if [[ "$(stat -c '%u:%g' "$SOCKET")" == "${UID_NUM}:${GID_NUM}" ]]; then
        echo "Fixed socket ownership with chown."
        return 0
      fi
    fi
    sleep 0.1
  done
  echo "ydotoold did not create a usable socket at $SOCKET" >&2
  exit 1
}

case "${1:-}" in
  --stop)
    stop_daemon
    echo "Stopped ydotoold and removed $SOCKET"
    ;;
  --env-only)
    echo "export YDOTOOL_SOCKET=$SOCKET"
    ;;
  --help|-h)
    sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'
    ;;
  "")
    start_as_user
    export YDOTOOL_SOCKET="$SOCKET"
    echo ""
    echo "Add to ~/.bashrc or ~/.zshrc:"
    echo "  export YDOTOOL_SOCKET=$SOCKET"
    echo ""
    echo "Testing injection (focus a text field first)..."
    if ydotool type "ydotool ok"; then
      echo "ydotool works."
    else
      echo "ydotool test failed. Check: ls -la $SOCKET" >&2
      exit 1
    fi
    ;;
  *)
    echo "Unknown option: $1 (try --help)" >&2
    exit 1
    ;;
esac
