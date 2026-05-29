#!/usr/bin/env bash
# Manage keyd: install config, start/stop/status.
#
# Usage:
#   bash scripts/keyd_ctl.sh start
#   bash scripts/keyd_ctl.sh stop
#   bash scripts/keyd_ctl.sh status
#   bash scripts/keyd_ctl.sh install
#   bash scripts/keyd_ctl.sh reload
#   bash scripts/keyd_ctl.sh app-test    # foreground keyd-application-mapper -v
#   bash scripts/keyd_ctl.sh app-start   # background per-app mapper
#   bash scripts/keyd_ctl.sh app-stop
#
# Notes:
# - Installs repo config to /etc/keyd/default.conf (requires sudo).
# - Per-app remaps (keyd/app.conf) install to ~/.config/keyd/app.conf and are
#   handled by keyd-application-mapper (experimental; needs active-window info).
# - Disable GNOME Tweaks Caps/Left Ctrl swap while keyd is active to avoid double remaps.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONFIG_SRC="$ROOT/keyd/default.conf"
CONFIG_DST="/etc/keyd/default.conf"
TOGGLE_SCRIPT_SRC="$ROOT/scripts/espanso_toggle_mode.sh"
TOGGLE_SCRIPT_DST="/usr/local/bin/espanso-toggle-mode"
KEYD_CMD_LOG="/tmp/espanso-keyd-cmd.log"
APP_CONFIG_SRC="$ROOT/keyd/app.conf"
APP_CONFIG_DST="${HOME}/.config/keyd/app.conf"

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

install_app_config() {
  [[ -f "$APP_CONFIG_SRC" ]] || return 0
  local dir
  dir="$(dirname "$APP_CONFIG_DST")"
  mkdir -p "$dir"
  install -m 644 "$APP_CONFIG_SRC" "$APP_CONFIG_DST"
  # If this script was run under sudo, the files would be root-owned; hand them
  # back to the session user so the mapper (run as you) can read app.conf.
  if [[ -n "${SUDO_USER:-}" ]]; then
    chown -R "${SUDO_USER}:${SUDO_USER}" "$dir" 2>/dev/null || true
  fi
}

install_config() {
  if [[ ! -f "$CONFIG_SRC" ]]; then
    echo "Missing config: $CONFIG_SRC" >&2
    exit 1
  fi
  sudo install -d /etc/keyd
  sudo install -m 644 "$CONFIG_SRC" "$CONFIG_DST"
  install_toggle_wrapper
  install_app_config
  echo "Installed:"
  echo "  $CONFIG_DST"
  echo "  $TOGGLE_SCRIPT_DST (wrapper -> $TOGGLE_SCRIPT_SRC)"
  echo "  $APP_CONFIG_DST (per-app remaps)"
}

app_test() {
  install_app_config
  echo "Running keyd-application-mapper in the foreground (-v)."
  echo "Focus LyX and watch for its window class/title; press ; and ' to test."
  echo "If LyX is not detected here, per-app mapping won't work on this session."
  echo "Ctrl+C to stop."
  echo
  exec keyd-application-mapper -v
}

app_start() {
  install_app_config
  # The mapper runs as `python3 /usr/bin/keyd-application-mapper`, so match the
  # full command line (-f), not the exact process name (-x, which sees python3).
  pkill -f keyd-application-mapper 2>/dev/null || true
  keyd-application-mapper -d
  echo "keyd-application-mapper started in the background."
}

app_stop() {
  pkill -f keyd-application-mapper 2>/dev/null || true
  echo "keyd-application-mapper stopped."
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
  echo
  echo "=== per-app remap (keyd-application-mapper) ==="
  if [[ -f "$APP_CONFIG_DST" ]]; then
    ls -l "$APP_CONFIG_DST"
  else
    echo "Not installed: $APP_CONFIG_DST"
  fi
  if pgrep -f keyd-application-mapper >/dev/null 2>&1; then
    echo "mapper: running"
  else
    echo "mapper: not running (start: bash scripts/keyd_ctl.sh app-start)"
  fi
  if id -nG 2>/dev/null | tr ' ' '\n' | grep -qx keyd; then
    echo "keyd group: yes (socket access OK)"
  else
    echo "keyd group: NO -> sudo usermod -aG keyd \"\$USER\" then log out/in"
  fi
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
  app-test)
    app_test
    ;;
  app-start)
    app_start
    ;;
  app-stop)
    app_stop
    ;;
  --help|-h|"")
    sed -n '2,18p' "$0" | sed 's/^# \{0,1\}//'
    ;;
  *)
    echo "Unknown option: $1 (try --help)" >&2
    exit 1
    ;;
esac
