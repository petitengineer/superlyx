#!/usr/bin/env bash
set -euo pipefail

# Usage:
#   ./paste_and_keys.sh "text to paste" "PRECMD" [action1 action2 ...]
# Examples:
#   ./paste_and_keys.sh "Hello" "" left enter
#   ./paste_and_keys.sh "Hello" "C-m" left
# PRECMD examples: "C-m" (Control+M), "C-S-a" (Ctrl+Shift+a), "leftctrl" etc.
# If PRECMD is empty string (""), it's skipped.

export YDOTOOL_SOCKET=/tmp/.ydotool_socket

declare -A KEYCODES=(
  [esc]=1 [tab]=15 [enter]=28 [backspace]=14 [space]=57
  [left]=105 [right]=106 [up]=103 [down]=108
  [leftctrl]=29 [rightctrl]=97 [leftshift]=42 [rightshift]=54
  [leftalt]=56 [rightalt]=100
  [m]=50 [v]=47 [x]=45 [f24]=194
  [a]=30 [b]=48 [c]=46 [d]=32 [e]=18 [f]=33 [g]=34
  [h]=35 [i]=23 [j]=36 [k]=37 [l]=38 [m]=50 [n]=49
  [o]=24 [p]=25 [q]=16 [r]=19 [s]=31 [t]=20 [u]=22 [v]=47
)

if [ "$#" -lt 1 ]; then
  echo "Usage: $0 \"text to paste\" [precmd] [action1 action2 ...]" >&2
  exit 2
fi

PASTE_TEXT="$1"
shift

# Determine if a PRECMD was provided. If no second positional argument provided,
# treat PRECMD as empty and ACTIONS are empty or from remaining args.
if [ "$#" -ge 1 ]; then
  PRECMD="$1"
  shift
else
  PRECMD=""
fi

ACTIONS=("$@")

echo "=== generalpaste.sh ===" >&2
echo "PASTE_TEXT=$(printf %q "$PASTE_TEXT")" >&2
echo "PRECMD=$(printf %q "$PRECMD")" >&2
if [ "${#ACTIONS[@]}" -eq 0 ]; then
  echo "ACTIONS=(none)" >&2
else
  _quoted_actions=()
  for _a in "${ACTIONS[@]}"; do
    _quoted_actions+=("$(printf %q "$_a")")
  done
  echo "ACTIONS=(${_quoted_actions[*]})" >&2
fi
echo "--- executing ---" >&2

# Helper: send a single keycode (press+release) and then small sleep
send_keycode() {
  local code="$1"
  ydotool key "${code}:1" "${code}:0"
  sleep 0.05
}

# Helper: send a single literal character or string via ydotool type
send_type() {
  ydotool type -- "$1"
  sleep 0.05
}

# Parse token like "C-m", "C-S-a", "leftctrl", "left", single chars, or names
# and send appropriate ydotool events.
send_token() {
  local token="$1"
  # Normalize
  token_lc="$(tr 'A-Z' 'a-z' <<<"$token")"

  # If token uses modifier syntax like C- (Ctrl), S- (Shift), A- (Alt)
  # Support multiple modifiers separated by '-' before a final key, e.g., C-S-a
  if [[ "$token" =~ ([cCsSaA]-).+ ]]; then
    # Split on '-'
    IFS='-' read -r -a parts <<< "$token"
    local last="${parts[-1]}"
    local mods=("${parts[@]:0:${#parts[@]}-1}")

    # Press modifiers down
    for m in "${mods[@]}"; do
      case "${m,,}" in
        c|c) send_modifier_down leftctrl ;;
        s) send_modifier_down leftshift ;;
        a) send_modifier_down leftalt ;;
        *) : ;;
      esac
    done

    # Send the final key (either a named key or a single char)
    if code="${KEYCODES[${last,,}]:-}"; then
      send_keycode "$code"
    else
      # single character or string
      send_type "$last"
    fi

    # Release modifiers (reverse order)
    for (( idx=${#mods[@]}-1 ; idx>=0 ; idx-- )); do
      m="${mods[idx]}"
      case "${m,,}" in
        c|c) send_modifier_up leftctrl ;;
        s) send_modifier_up leftshift ;;
        a) send_modifier_up leftalt ;;
        *) : ;;
      esac
    done
    return
  fi

  # If token maps directly to a keycode name
  if code="${KEYCODES[$token_lc]:-}"; then
    send_keycode "$code"
    return
  fi

  # If token looks like "sleep=0.1" or "sleep:0.1"
  if [[ "$token_lc" == sleep=* || "$token_lc" == sleep:* ]]; then
    val="${token#*=}"; val="${val#*:}"
    if [[ $val =~ ^[0-9]*\.?[0-9]+$ ]]; then
      sleep "$val"
    fi
    return
  fi

  # Otherwise send as typed text
  send_type "$token"
}

send_modifier_down() {
  case "$1" in
    leftctrl) ydotool key 29:1 ;; 
    leftshift) ydotool key 42:1 ;;
    leftalt) ydotool key 56:1 ;;
    rightctrl) ydotool key 97:1 ;;
    rightshift) ydotool key 54:1 ;;
    rightalt) ydotool key 100:1 ;;
  esac
  sleep 0.02
}

send_modifier_up() {
  case "$1" in
    leftctrl) ydotool key 29:0 ;; 
    leftshift) ydotool key 42:0 ;;
    leftalt) ydotool key 56:0 ;;
    rightctrl) ydotool key 97:0 ;;
    rightshift) ydotool key 54:0 ;;
    rightalt) ydotool key 100:0 ;;
  esac
  sleep 0.02
}
# wl-paste
wl-copy "$PASTE_TEXT"
# wl-copy "HELLO WORLD"

# If PRECMD provided and not empty string, send it
if [ -n "$PRECMD" ]; then
  send_token "$PRECMD"
fi
sleep 0.1
wl-paste
# Put text on Wayland clipboard (two wl-copy calls to preserve glitch-based paste)
# wl-copy "$PASTE_TEXT"

# Small delay before the glitch trigger (retain original behavior)
sleep 0.05

# Now perform actions after paste
for act in "${ACTIONS[@]}"; do
  send_token "$act"
done
