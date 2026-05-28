#!/usr/bin/env bash
# Helper script to install espanso on Fedora and describe a LyX test setup.
#
# This DOES NOT touch your espanso config automatically, it only:
# - Installs espanso + espanso-wayland (via COPR)
# - Ensures the wayland binary has the required capability
# - Registers and starts the espanso service
# - Prints instructions for adding a LyX-only test match file
#
# Usage (Fedora 4x / Wayland, run in a normal desktop terminal):
#   bash scripts/espanso_lyx_test.sh

set -euo pipefail

echo "=== espanso LyX test installer (Fedora / Wayland) ==="

if ! command -v dnf >/dev/null 2>&1; then
  echo "This helper assumes a Fedora-based system with dnf." >&2
  exit 1
fi

echo
echo "[1/4] Enable COPR repo (eclipseo/espanso) and install espanso-wayland..."
echo "    sudo dnf copr enable eclipseo/espanso"
echo "    sudo dnf install espanso espanso-wayland"
read -rp "Run these commands now? [y/N] " ans
if [[ ${ans:-N} =~ ^[Yy]$ ]]; then
  sudo dnf copr enable -y eclipseo/espanso
  sudo dnf install -y espanso espanso-wayland
else
  echo "Skipping dnf install step (you can run it manually later)."
fi

if ! command -v espanso-wayland >/dev/null 2>&1; then
  echo
  echo "espanso-wayland is not on PATH yet. Install it first, then re-run this script."
  exit 0
fi

echo
echo "[2/4] Grant required capabilities to espanso-wayland (EVDEV on Wayland)..."
echo "    sudo setcap \"cap_dac_override+p\" \"\$(which espanso-wayland)\""
read -rp "Run setcap now? [y/N] " ans2
if [[ ${ans2:-N} =~ ^[Yy]$ ]]; then
  sudo setcap "cap_dac_override+p" "$(command -v espanso-wayland)"
else
  echo "Skipping setcap (espanso may fail to see key events without it)."
fi

echo
echo "[3/4] Register espanso service and start Wayland worker..."
echo "    espanso service unregister || :"
echo "    espanso service register"
echo "    espanso-wayland start --unmanaged"
read -rp "Run these now? [y/N] " ans3
if [[ ${ans3:-N} =~ ^[Yy]$ ]]; then
  espanso service unregister || :
  espanso service register
  espanso-wayland start --unmanaged &
  disown || true
else
  echo "Skipping service setup (you can run the commands manually)."
fi

echo
echo "[4/4] Configure keyboard layout for Wayland (important on Fedora)..."
echo "Open ~/.config/espanso/config/default.yml (create if missing) and add:"
cat <<'EOF'

keyboard_layout:
  rules: "evdev"
  model: "pc105"
  layout: "us"      # or your layout, e.g. 'fr', 'de', ...

# Optional but often helpful on Wayland:
backend: clipboard
evdev_modifier_delay: 20

EOF

echo
echo "=== LyX test match file ==="
echo "Create ~/.config/espanso/match/lyx-test.yml with contents like:"
cat <<'EOF'

# LyX-only espanso test matches.
# Trigger in LyX:
#   :lyxok  -> ESPANSO_LYX_OK
#   :eq     -> \equiv

filter_title: "LyX"

matches:
  - trigger: ":lyxok"
    replace: "ESPANSO_LYX_OK"
    force_mode: clipboard

  - trigger: ":e"
    replace: "\\ensuremath{}"
    force_mode: clipboard

  - trigger: ":eq"
    replace: "\\equiv"
    force_mode: clipboard

EOF

echo
echo "Then restart espanso in your session:"
echo "    espanso restart   # or espanso-wayland start --unmanaged"
echo
echo "Test in LyX:"
echo "  1) Focus a LyX document body."
echo "  2) Type ':lyxok' and a space or punctuation that completes the trigger."
echo "  3) You should see 'ESPANSO_LYX_OK' appear instead of ':lyxok'."
echo "  4) Repeat with ':eq' to see if '\\equiv' expands correctly."
echo
echo "If nothing expands:"
echo "  - Run 'espanso status' to ensure the worker is running."
echo "  - Double-check keyboard_layout in default.yml under Wayland."
echo "  - Try a simple trigger (e.g. ':espanso') in a plain text editor first."
echo
echo "Done. Adjust the test matches once you confirm LyX + espanso behave correctly."

