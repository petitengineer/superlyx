#!/usr/bin/env bash
# Toggle espanso match mode: LyX hotstrings <-> Lean unicode symbols.
#
# Uses a single symlink (~/.config/espanso/match/active.yml) that points at
# the repo source file for the selected mode.
#
# Bound from keyd: Ctrl+Super+E
# Can also run manually:
#   espanso-toggle-mode
#   espanso-toggle-mode --status
#   espanso-toggle-mode lyx|unicode

set -euo pipefail

# keyd runs command() with a minimal environment; ensure sbin (runuser) and the
# usual bin dirs (espanso, notify-send) are always on PATH.
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin${PATH:+:$PATH}"

# keyd runs this as root with no HOME; set -u would abort before we can re-exec
# as the target user. Provide a safe fallback (the re-exec sets the real HOME).
: "${HOME:=/root}"

LOG_FILE="/tmp/espanso-toggle-mode.log"
log() {
  printf '%s [euid=%s] %s\n' "$(date '+%F %T')" "$(id -u)" "$*" >> "$LOG_FILE" 2>/dev/null || true
}

find_repo_root() {
  if [[ -n "${LINUXSHORTCUTS_ROOT:-}" && -f "${LINUXSHORTCUTS_ROOT}/espanso-lyx-test.yml" ]]; then
    echo "$LINUXSHORTCUTS_ROOT"
    return 0
  fi
  local script_root
  script_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
  if [[ -f "${script_root}/espanso-lyx-test.yml" ]]; then
    echo "$script_root"
    return 0
  fi
  echo "Cannot find LinuxShortcuts repo (set LINUXSHORTCUTS_ROOT)." >&2
  exit 1
}

ROOT="$(find_repo_root)"
TARGET_USER="${ESPANSO_TOGGLE_USER:-Jonny}"
STATE_FILE="${XDG_CACHE_HOME:-$HOME/.cache}/espanso/active_match_mode"
MATCH_DIR="${HOME}/.config/espanso/match"
SCRIPT_DIR="${MATCH_DIR}/scripts"
ACTIVE_LINK="${MATCH_DIR}/active.yml"
LYX_SRC="${ROOT}/espanso-lyx-test.yml"
UNICODE_SRC="${ROOT}/lean-symbols/unicode-math-symbols.yml"

reexec_as_target_user() {
  if [[ "$(id -un)" == "$TARGET_USER" ]]; then
    return 0
  fi
  if [[ "$(id -u)" -ne 0 ]]; then
    return 0
  fi
  local uid
  uid="$(id -u "$TARGET_USER")"
  log "re-exec as $TARGET_USER (args: $*)"
  exec runuser -u "$TARGET_USER" -- \
    env HOME="/home/$TARGET_USER" \
        PATH="$PATH" \
        XDG_RUNTIME_DIR="/run/user/$uid" \
        DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus" \
        ESPANSO_TOGGLE_USER="$TARGET_USER" \
        LINUXSHORTCUTS_ROOT="$ROOT" \
        "$0" "$@"
}

notify() {
  local title="$1" body="$2"
  if command -v notify-send >/dev/null 2>&1; then
    notify-send -a "espanso" -i input-keyboard "$title" "$body" 2>/dev/null || true
  fi
}

espanso_session_env() {
  export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
  export DBUS_SESSION_BUS_ADDRESS="${DBUS_SESSION_BUS_ADDRESS:-unix:path=$XDG_RUNTIME_DIR/bus}"
}

deploy_handler_scripts() {
  mkdir -p "$SCRIPT_DIR"
  cp "$ROOT/scripts/espanso_lyx_hotstring_handler.py" "$SCRIPT_DIR/"
  cp "$ROOT/scripts/espanso_lyx_hotstrings_data.py" "$SCRIPT_DIR/"
  chmod +x "$SCRIPT_DIR/espanso_lyx_hotstring_handler.py"
}

remove_legacy_match_files() {
  rm -f "$MATCH_DIR/lyx-test.yml" "$MATCH_DIR/unicode-math-symbols.yml"
  rm -rf "$MATCH_DIR/disabled"
}

set_active_mode() {
  local target="$1"
  mkdir -p "$MATCH_DIR"
  deploy_handler_scripts
  remove_legacy_match_files
  ln -sf "$target" "$ACTIVE_LINK"
}

enable_lyx() {
  set_active_mode "$LYX_SRC"
  echo "lyx" > "$STATE_FILE"
}

enable_unicode() {
  set_active_mode "$UNICODE_SRC"
  echo "unicode" > "$STATE_FILE"
}

current_mode() {
  if [[ -L "$ACTIVE_LINK" ]]; then
    local target
    target="$(readlink -f "$ACTIVE_LINK")"
    case "$target" in
      "$LYX_SRC") echo "lyx" ;;
      "$UNICODE_SRC") echo "unicode" ;;
      *) echo "unknown" ;;
    esac
    return
  fi
  if [[ -f "$STATE_FILE" ]]; then
    cat "$STATE_FILE"
    return
  fi
  echo "unknown"
}

reload_espanso() {
  if ! command -v espanso >/dev/null 2>&1; then
    echo "espanso not found in PATH" >&2
    return 1
  fi
  espanso_session_env
  espanso service stop 2>/dev/null || true
  espanso service start --unmanaged 2>/dev/null || espanso-wayland start --unmanaged &
  sleep 1
  espanso cmd enable 2>/dev/null || true
}

show_status() {
  echo "Active espanso match mode: $(current_mode)"
  echo "State file: $STATE_FILE"
  if [[ -L "$ACTIVE_LINK" ]]; then
    ls -l "$ACTIVE_LINK"
    echo "Target: $(readlink -f "$ACTIVE_LINK")"
  else
    echo "Symlink not set: $ACTIVE_LINK"
  fi
}

switch_to() {
  local mode="$1" title body
  case "$mode" in
    lyx)
      enable_lyx
      reload_espanso
      title="Espanso: LyX hotstrings"
      body="Math/LyX mode active (e.g. jej, fsmf)."
      ;;
    unicode)
      enable_unicode
      reload_espanso
      title="Espanso: Unicode symbols"
      body="Lean unicode mode active (e.g. \\\\alpha then Tab)."
      ;;
  esac
  log "switched to $mode"
  echo "Switched to $mode mode."
  notify "$title" "$body"
}

main() {
  reexec_as_target_user "$@"
  log "run as $(id -un) (args: ${*:-toggle})"

  case "${1:-toggle}" in
    lyx)
      switch_to lyx
      ;;
    unicode)
      switch_to unicode
      ;;
    toggle)
      if [[ "$(current_mode)" == "lyx" ]]; then
        switch_to unicode
      else
        switch_to lyx
      fi
      ;;
    --status|status)
      show_status
      ;;
    *)
      echo "Usage: $0 [toggle|lyx|unicode|status]" >&2
      exit 1
      ;;
  esac
}

main "$@"
