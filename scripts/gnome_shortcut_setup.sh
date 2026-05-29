#!/usr/bin/env bash
# Register a GNOME custom keyboard shortcut (Ctrl+Super+E) that toggles the
# espanso match mode. Runs entirely in the user session (no sudo, no keyd
# command()), so notify-send and espanso work normally.
#
# Usage:
#   bash scripts/gnome_shortcut_setup.sh            # install shortcut
#   bash scripts/gnome_shortcut_setup.sh --remove   # remove shortcut
#   bash scripts/gnome_shortcut_setup.sh --status

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LAUNCHER="${HOME}/.local/bin/espanso-toggle-mode"
TOGGLE_SRC="${ROOT}/scripts/espanso_toggle_mode.sh"

SCHEMA="org.gnome.settings-daemon.plugins.media-keys"
CUSTOM_SCHEMA="${SCHEMA}.custom-keybinding"
KEY_PATH="/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/espanso-toggle/"
BINDING="<Primary><Super>e"

install_launcher() {
  mkdir -p "$(dirname "$LAUNCHER")"
  cat > "$LAUNCHER" <<EOF
#!/usr/bin/env bash
export LINUXSHORTCUTS_ROOT="$ROOT"
exec /usr/bin/bash "$TOGGLE_SRC" toggle
EOF
  chmod +x "$LAUNCHER"
}

list_contains() {
  gsettings get "$SCHEMA" custom-keybindings | grep -q "$KEY_PATH"
}

add_to_list() {
  local current
  current="$(gsettings get "$SCHEMA" custom-keybindings)"
  if [[ "$current" == "@as []" || "$current" == "[]" ]]; then
    gsettings set "$SCHEMA" custom-keybindings "['$KEY_PATH']"
  elif ! list_contains; then
    # Insert our path into the existing list.
    gsettings set "$SCHEMA" custom-keybindings \
      "$(printf '%s' "$current" | sed "s/]$/, '$KEY_PATH']/")"
  fi
}

remove_from_list() {
  local current
  current="$(gsettings get "$SCHEMA" custom-keybindings)"
  current="${current//\'$KEY_PATH\', /}"
  current="${current//, \'$KEY_PATH\'/}"
  current="${current//\'$KEY_PATH\'/}"
  [[ "$current" == "[]" || -z "$current" ]] && current="@as []"
  gsettings set "$SCHEMA" custom-keybindings "$current"
}

install_shortcut() {
  install_launcher
  add_to_list
  gsettings set "${CUSTOM_SCHEMA}:${KEY_PATH}" name "Espanso toggle mode"
  gsettings set "${CUSTOM_SCHEMA}:${KEY_PATH}" command "$LAUNCHER"
  gsettings set "${CUSTOM_SCHEMA}:${KEY_PATH}" binding "$BINDING"
  echo "Installed GNOME shortcut: $BINDING -> $LAUNCHER"
  echo "Launcher runs: $TOGGLE_SRC toggle"
}

remove_shortcut() {
  remove_from_list
  echo "Removed GNOME shortcut entry from custom-keybindings list."
  echo "(Launcher left in place: $LAUNCHER)"
}

show_status() {
  echo "custom-keybindings: $(gsettings get "$SCHEMA" custom-keybindings)"
  if list_contains; then
    echo "name:    $(gsettings get "${CUSTOM_SCHEMA}:${KEY_PATH}" name 2>/dev/null)"
    echo "command: $(gsettings get "${CUSTOM_SCHEMA}:${KEY_PATH}" command 2>/dev/null)"
    echo "binding: $(gsettings get "${CUSTOM_SCHEMA}:${KEY_PATH}" binding 2>/dev/null)"
  else
    echo "espanso-toggle shortcut not registered."
  fi
  echo "launcher: $LAUNCHER $([[ -x "$LAUNCHER" ]] && echo '(present)' || echo '(missing)')"
}

case "${1:-}" in
  ""|install)
    install_shortcut
    ;;
  --remove|remove)
    remove_shortcut
    ;;
  --status|status)
    show_status
    ;;
  *)
    echo "Usage: $0 [install|--remove|--status]" >&2
    exit 1
    ;;
esac
