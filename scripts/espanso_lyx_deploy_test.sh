#!/usr/bin/env bash
# Deploy LyX espanso matches + hotstring handler (lyxpipe command-sequence).
#
#   bash scripts/espanso_lyx_deploy_test.sh
#
# LyX-only workflow: disable espanso when not in LyX (espanso cmd disable / toggle_key).

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONFIG_DIR="${HOME}/.config/espanso"
MATCH_DIR="${CONFIG_DIR}/match"
SCRIPT_DIR="${MATCH_DIR}/scripts"

echo "=== Deploying Espanso LyX config ==="
echo "  (hotstrings: edit scripts/espanso_lyx_hotstrings_data.py)"
python3 "${ROOT}/scripts/gen_espanso_lyx_hotstrings.py"
mkdir -p "${CONFIG_DIR}/config" "${SCRIPT_DIR}"

# active.yml is a real file (not a symlink): espanso's watcher reloads on a
# content change but not on a symlink retarget. rm first to drop any stale
# symlink so we don't write through it into the repo source.
rm -f "${MATCH_DIR}/active.yml"
cp "${ROOT}/espanso-lyx-test.yml" "${MATCH_DIR}/active.yml"
rm -f "${MATCH_DIR}/lyx-test.yml" "${MATCH_DIR}/unicode-math-symbols.yml"
cp "${ROOT}/scripts/espanso_lyx_hotstring_handler.py" "${SCRIPT_DIR}/espanso_lyx_hotstring_handler.py"
cp "${ROOT}/scripts/espanso_lyx_hotstrings_data.py" "${SCRIPT_DIR}/espanso_lyx_hotstrings_data.py"
cp "${ROOT}/scripts/espanso_lyx_lyxpipe.sh" "${SCRIPT_DIR}/espanso_lyx_lyxpipe.sh"
chmod +x "${SCRIPT_DIR}/espanso_lyx_hotstring_handler.py"
chmod +x "${SCRIPT_DIR}/espanso_lyx_lyxpipe.sh"
rm -f "${SCRIPT_DIR}/generalpaste.sh" "${SCRIPT_DIR}/ydotooltest.sh"
rm -f "${MATCH_DIR}/_lyx-test.yml" "${SCRIPT_DIR}/lyx_focus.py" "${CONFIG_DIR}/config/lyx.yml"

echo "Deployed:"
echo "  ${MATCH_DIR}/active.yml (copy of ${ROOT}/espanso-lyx-test.yml)"
echo "  ${SCRIPT_DIR}/espanso_lyx_hotstring_handler.py"
echo "  ${SCRIPT_DIR}/espanso_lyx_hotstrings_data.py"
echo "  ${SCRIPT_DIR}/espanso_lyx_lyxpipe.sh"
echo

if command -v espanso >/dev/null 2>&1; then
  echo "Starting espanso (unmanaged Wayland mode)..."
  espanso service stop 2>/dev/null || true
  espanso service start --unmanaged 2>/dev/null || espanso-wayland start --unmanaged &
  espanso cmd enable 2>/dev/null || true
  sleep 1
  echo
  espanso status 2>/dev/null || true
  echo
  echo "Loaded matches containing 'lyx':"
  espanso match list 2>/dev/null | grep -i lyx || echo "  (none)"
else
  echo "espanso not in PATH — restart manually after install."
fi

echo
echo "=== Manual test checklist ==="
cat <<'EOF'
  1) LyX server pipes enabled (~/.lyx/lyxpipe.in)
  2) In LyX (espanso on): jsmj then jjj/fjf/fjj; jej for \\ensuremath{}; jsrj for \\sqrt{}
  3) Outside LyX: espanso cmd disable (or bind toggle_key / a GNOME shortcut)

  Toggle espanso:
     espanso cmd toggle
  Double-press key (add to ~/.config/espanso/config/default.yml):
     toggle_key: RIGHT_CTRL
EOF
