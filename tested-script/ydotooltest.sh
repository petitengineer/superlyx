#!/usr/bin/env bash
set -e
set -u
set -o pipefail

export YDOTOOL_SOCKET=/tmp/.ydotool_socket

# Put "Hello World!" on the Wayland clipboard (wl-copy blocks until done)
#printf '%s' '\ensuremath{}2' | wl-copy
wl-copy \\ensuremath{}

# Alt-Tab to the next window (blocking)
# Alt = 56, Tab = 15
#ydotool key 56:1 15:1 15:0 56:0


# Small delay to let the WM switch focus (adjust or remove if your WM is fast)
#sleep 1.05

# Ctrl + M
#ydotool key CRTL M
ydotool key 29:1 50:1 50:0 29:0
sleep 0.05 

# Ctrl+V to paste (blocking)
# Ctrl = 29, V = 47
#ydotool key 29:1 47:1 47:0 29:0
# wl-copy \\ensuremath{}
#keyd do f23
sleep 0.05
# Left key
ydotool key 105:1 105:0

# Small delay to let the WM switch focus (adjust or remove if your WM is fast)
#sleep 0.05

# Alt-Tab to the next window (blocking)
# Alt = 56, Tab = 15
#ydotool key 56:1 15:1 15:0 56:0
