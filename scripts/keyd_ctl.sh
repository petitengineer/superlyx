#!/usr/bin/env bash
# Manage keyd: install config, start/stop/status.
#
# Usage:
#   bash scripts/keyd_ctl.sh start
#   bash scripts/keyd_ctl.sh stop
#   bash scripts/keyd_ctl.sh status
#   bash scripts/keyd_ctl.sh install
#   bash scripts/keyd_ctl.sh reload
#
# Notes:
# - Installs repo config to /etc/keyd/default.conf (requires sudo).
# - Disable GNOME Tweaks Caps/Left Ctrl swap while keyd is active to avoid double remaps.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONFIG_SRC="$ROOT/keyd/default.conf"
CONFIG_DST="/etc/keyd/default.conf"
TOGGLE_SCRIPT_SRC="$ROOT/scripts/espanso_toggle_mode.sh"
TOGGLE_SCRIPT_DST="/usr/local/bin/espanso-toggle-mode"
KEYD_CMD_LOG="/tmp/espanso-keyd-cmd.log"

install_toggle_wrapper() {
  sudo tee "$TOGGLE_SCRIPT_DST" >/dev/null <<EOF
#!/usr/bin/env bash
# Wrapper invoked by keyd command() (runs as root with a minimal env).
# First line logs unconditionally so we can confirm keyd actually fired it.
echo "\$(date '+%F %T') keyd fired wrapper (euid=\$(id -u)) args: \$*" >> "$KEYD_CMD_LOG" 2>/dev/null || true
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
export LINUXSHORTCUTS_ROOT="$ROOT"
exec /usr/bin/bash "$TOGGLE_SCRIPT_SRC" toggle >> "$KEYD_CMD_LOG" 2>&1
EOF
  sudo chmod 755 "$TOGGLE_SCRIPT_DST"
  sudo touch "$KEYD_CMD_LOG" 2>/dev/null || true
  sudo chmod 666 "$KEYD_CMD_LOG" 2>/dev/null || true
}

install_config() {
  if [[ ! -f "$CONFIG_SRC" ]]; then
    echo "Missing config: $CONFIG_SRC" >&2
    exit 1
  fi
  sudo install -d /etc/keyd
  sudo install -m 644 "$CONFIG_SRC" "$CONFIG_DST"
  install_toggle_wrapper
  echo "Installed:"
  echo "  $CONFIG_DST"
  echo "  $TOGGLE_SCRIPT_DST (wrapper -> $TOGGLE_SCRIPT_SRC)"
}

start_keyd() {
  install_config
  sudo systemctl enable --now keyd
  sudo keyd reload 2>/dev/null || sudo systemctl restart keyd || true
  echo
  systemctl status keyd --no-pager || true
  echo
  echo "NOTE: restart espanso AFTER keyd so it reads the 'keyd virtual keyboard':"
  echo "  bash scripts/start_espanso_lyx_test_session.sh"
}

reload_keyd() {
  install_config
  sudo keyd reload 2>/dev/null || sudo systemctl restart keyd
  echo "keyd reloaded."
}

stop_keyd() {
  sudo systemctl stop keyd 2>/dev/null || true
  echo "keyd stopped."
}

show_status() {
  echo "=== keyd service ==="
  systemctl status keyd --no-pager 2>/dev/null || echo "keyd service not running"
  echo
  echo "=== installed config ==="
  if [[ -f "$CONFIG_DST" ]]; then
    ls -l "$CONFIG_DST"
  else
    echo "Not installed: $CONFIG_DST"
  fi
  echo
  echo "=== espanso toggle wrapper ==="
  if [[ -f "$TOGGLE_SCRIPT_DST" ]]; then
    ls -l "$TOGGLE_SCRIPT_DST"
  else
    echo "Not installed: $TOGGLE_SCRIPT_DST (run: bash scripts/keyd_ctl.sh install)"
  fi
  echo
  echo "Ctrl+Super+E is bound in keyd ([control+meta] e = command(...))."
  echo "After pressing it, check whether keyd fired the wrapper:"
  echo "  tail -n 20 $KEYD_CMD_LOG"
}

case "${1:-}" in
  start)
    start_keyd
    ;;
  stop)
    stop_keyd
    ;;
  status)
    show_status
    ;;
  install)
    install_config
    ;;
  reload)
    reload_keyd
    ;;
  --help|-h|"")
    sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'
    ;;
  *)
    echo "Unknown option: $1 (try --help)" >&2
    exit 1
    ;;
esac
