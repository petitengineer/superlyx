#!/usr/bin/env bash
# Install Hawck from source on Fedora (no official RPM).
#
# Hawck intercepts keys system-wide and runs .hwk (Lua) scripts.
# See: https://github.com/snyball/hawck
#
# Usage (normal desktop terminal):
#   bash scripts/hawck_install.sh
#
# After install: log out and back in (hawck-input-share group), then run
#   bash scripts/hawck_space_leader_test.sh

set -euo pipefail

REPO_URL="https://github.com/snyball/hawck.git"
CLONE_DIR="${HAWCK_SRC:-$HOME/src/hawck}"

echo "=== Hawck installer (Fedora, build from source) ==="

if ! command -v dnf >/dev/null 2>&1; then
  echo "This helper assumes Fedora with dnf." >&2
  exit 1
fi

echo
echo "[1/6] Build dependencies..."
echo "    sudo dnf install -y meson ninja-build gcc gcc-c++ pkgconfig \\"
echo "        lua libnotify kbd python3 ruby git \\"
echo "        gtk3-devel gtksourceview3-devel wxGTK-devel"
read -rp "Install build deps now? [y/N] " ans
if [[ ${ans:-N} =~ ^[Yy]$ ]]; then
  sudo dnf install -y meson ninja-build gcc gcc-c++ pkgconfig \
    lua libnotify kbd python3 ruby git \
    gtk3-devel gtksourceview3-devel wxGTK-devel
fi

echo
echo "[2/6] Clone or update Hawck source at $CLONE_DIR ..."
mkdir -p "$(dirname "$CLONE_DIR")"
if [[ -d "$CLONE_DIR/.git" ]]; then
  git -C "$CLONE_DIR" pull --ff-only || true
else
  git clone --recurse-submodules -j8 "$REPO_URL" "$CLONE_DIR"
fi

echo
echo "[3/6] Build and install (sudo)..."
echo "    cd $CLONE_DIR && ./install.sh"
read -rp "Run ./install.sh now? [y/N] " ans2
if [[ ${ans2:-N} =~ ^[Yy]$ ]]; then
  (cd "$CLONE_DIR" && ./install.sh)
else
  echo "Skipping install. Run manually: cd $CLONE_DIR && ./install.sh"
fi

if ! command -v hawck-macrod >/dev/null 2>&1; then
  echo
  echo "hawck-macrod not found — install did not complete."
  exit 0
fi

echo
echo "[4/6] User setup (hawck-input-share group, ~/.local/share/hawck)..."
if [[ -x /usr/share/hawck/bin/hawck-user-setup.sh ]]; then
  /usr/share/hawck/bin/hawck-user-setup.sh
elif [[ -x "$CLONE_DIR/bin/hawck-user-setup.sh" ]]; then
  "$CLONE_DIR/bin/hawck-user-setup.sh"
else
  echo "hawck-user-setup.sh not found — add yourself to hawck-input-share manually."
fi

echo
echo "[5/6] /dev/uinput ACL (workaround until package handles it)..."
echo "    sudo setfacl -m 'g:uinput:rw' /dev/uinput"
read -rp "Run setfacl now? [y/N] " ans3
if [[ ${ans3:-N} =~ ^[Yy]$ ]]; then
  sudo setfacl -m 'g:uinput:rw' /dev/uinput
fi

echo
echo "[6/6] Enable hawck-inputd..."
echo "    sudo systemctl enable --now hawck-inputd"
read -rp "Enable hawck-inputd now? [y/N] " ans4
if [[ ${ans4:-N} =~ ^[Yy]$ ]]; then
  sudo systemctl enable --now hawck-inputd
fi

echo
echo "=== Hawck keymap (required) ==="
echo "Edit ~/.local/share/hawck/cfg.lua and set your layout, e.g.:"
echo '  keymap = "us",'
echo
echo "=== Next steps ==="
echo "  1) Log out and back in (hawck-input-share group)."
echo "  2) In a new session:"
echo "       hawck-macrod &"
echo "       bash scripts/hawck_space_leader_test.sh"
echo
echo "Panic disable all Hawck scripts: hold Escape, tap Space (ESC-SPC)."
echo "Done."
