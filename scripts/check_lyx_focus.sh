#!/usr/bin/env bash
# Quick shell snapshot of focus-detection methods (no Python required).
set -euo pipefail

echo "=== Session ==="
echo "XDG_SESSION_TYPE=${XDG_SESSION_TYPE:-unset}"
echo "WAYLAND_DISPLAY=${WAYLAND_DISPLAY:-unset}"
echo "DISPLAY=${DISPLAY:-unset}"

echo ""
echo "=== xdotool+xprop (XWayland only; avoids getwindowclassname — it crashes on Wayland) ==="
if command -v xdotool >/dev/null && command -v xprop >/dev/null; then
  if wid=$(xdotool getactivewindow 2>/dev/null); then
    echo "active_window_id=$wid"
    xprop -id "$wid" WM_CLASS WM_NAME 2>/dev/null | sed 's/^/  /'
  else
    echo "  FAILED (no X11 active window — normal when a native Wayland app is focused)"
  fi
else
  echo "  xdotool or xprop not installed"
fi

echo ""
echo "=== GNOME Shell Eval (Wayland-native focus) ==="
if command -v gdbus >/dev/null; then
  for js in \
    "global.display.focus_window ? global.display.focus_window.get_title() : 'null'" \
    "global.display.focus_window ? JSON.stringify(global.display.focus_window.get_wm_class()) : 'null'"
  do
    echo "  JS: $js"
    gdbus call --session \
      --dest org.gnome.Shell \
      --object-path /org/gnome/Shell \
      --method org.gnome.Shell.Eval \
      "$js" 2>&1 | sed 's/^/    /' || true
    echo ""
  done
else
  echo "  gdbus not found"
fi

echo "=== Tip ==="
echo "For continuous monitoring, run:  python3 scripts/check_lyx_focus.py --watch"
