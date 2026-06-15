# superlyx — Linux LyX / Lean math shortcuts

A keyboard-shortcut stack for fast math input on Linux, ported from the original
AutoHotkey LyX setup (`Remap.ahk`). It combines three layers:

- **espanso** — text expander that turns hotstrings into LaTeX/LyX commands and
  Lean-style Unicode math symbols.
- **ydotool** — low-level (uinput) key injection, used by the LyX hotstring
  handler to send cursor/control keys that espanso can't type directly.
- **keyd** — low-level keyboard remapper: Caps Lock becomes Ctrl/Esc, Left Ctrl
  toggles Caps Lock, and `Ctrl+Super+E` toggles espanso between the two match
  modes (LyX hotstrings ⇄ Lean Unicode).

Two espanso "modes" are swapped by overwriting a single active match file
(`~/.config/espanso/match/active.yml`). It's a real file copy rather than a
symlink, because espanso's watcher reloads on a content change but not on a
symlink retarget:

| Mode      | Source file                              | Example                       |
| --------- | ---------------------------------------- | ----------------------------- |
| `lyx`     | `espanso-lyx-test.yml`                   | `jej`, `fsmf`, `jjj`          |
| `unicode` | `lean-symbols/unicode-math-symbols.yml`  | `\alpha`+`Tab` → α            |

---

## Constraints / supported environment

This setup was built and tested on a very specific stack. It is **not** portable
as-is to other configurations without changes:

- **OS:** Fedora (dnf-based). The installer helper assumes `dnf` + COPR.
- **Display server:** **Wayland.** espanso runs in `--unmanaged` Wayland mode and
  uses the EVDEV backend. The `keyboard_layout` block in `default.yml` is
  Wayland-specific.
- **Desktop:** **GNOME.** Notifications use `notify-send`; the optional fallback
  toggle uses GNOME `gsettings` custom keybindings.
- **Architecture note:** keyd grabs the physical keyboard and exposes a *virtual*
  one. espanso must therefore be (re)started **after** keyd so it reads the keyd
  virtual device. The startup script enforces this ordering.

On X11, a different espanso backend applies and keyd interaction differs; the
scripts here are not tuned for it.

---

## Prerequisites (packages)

```bash
# espanso (Wayland build) via COPR
sudo dnf copr enable eclipseo/espanso
sudo dnf install espanso espanso-wayland

# key injection + remapping
sudo dnf install ydotool keyd

# usually already present
sudo dnf install python3 ripgrep
```

Python packages for regenerating the Lean Unicode map (only needed if you change
the symbol set):

```bash
pip install --user pyyaml requests
```

---

## First-time setup on a new machine

1. **Clone the repo** and `cd` into it.

2. **Install espanso** and grant it the EVDEV capability it needs on Wayland.
   The guided helper walks through COPR install, `setcap`, and service
   registration:

   ```bash
   bash scripts/espanso_lyx_test.sh
   ```

   Equivalent manual capability grant if you skip the helper:

   ```bash
   sudo setcap "cap_dac_override+p" "$(command -v espanso-wayland)"
   ```

3. **Configure the espanso global config.** Copy the Wayland settings into
   `~/.config/espanso/config/default.yml`:

   ```yaml
   toggle_key: OFF

   keyboard_layout:
     rules: "evdev"
     model: "pc105"
     layout: "us"            # change to your layout
     options: "ctrl:nocaps"

   backend: clipboard
   evdev_modifier_delay: 20
   ```

4. **Put your user in the `input` group** (needed for `/dev/uinput`), then log
   out and back in:

   ```bash
   sudo usermod -aG input "$USER"
   ```

5. **Install + start keyd** (installs the repo config to `/etc/keyd/default.conf`
   and the `Ctrl+Super+E` toggle wrapper to `/usr/local/bin/espanso-toggle-mode`):

   ```bash
   bash scripts/keyd_ctl.sh start
   ```

   > Disable any GNOME Tweaks "Caps ⇄ Ctrl" remap while keyd is active — running
   > both produces double remapping.

6. **Edit the toggle target user** if your username is not `Jonny`: set
   `TARGET_USER` (or export `ESPANSO_TOGGLE_USER`) in
   `scripts/espanso_toggle_mode.sh`. keyd runs the toggle as **root**, then the
   script re-execs as this user so espanso/notify-send work in your session.

7. **Start a session** (ydotoold + espanso, in the correct order):

   ```bash
   bash scripts/start_espanso_lyx_test_session.sh
   ```

---

## Daily usage

```bash
# start everything (ydotoold + espanso, after keyd)
bash scripts/start_espanso_lyx_test_session.sh

# check what's running
bash scripts/start_espanso_lyx_test_session.sh --status

# stop the session
bash scripts/start_espanso_lyx_test_session.sh --stop
```

**Keys (from keyd):**

- `Caps Lock` held → Ctrl; tapped → Esc
- `Left Ctrl` tapped → toggle Caps Lock on/off
- `Ctrl+Super+E` → toggle espanso between **lyx** and **unicode** modes
  (a GNOME notification shows the new mode)

**Manual mode switch** (same effect as the shortcut):

```bash
bash scripts/espanso_toggle_mode.sh           # toggle
bash scripts/espanso_toggle_mode.sh lyx        # force LyX mode
bash scripts/espanso_toggle_mode.sh unicode    # force Unicode mode
bash scripts/espanso_toggle_mode.sh --status   # show active mode
```

---

## Per-application remaps (experimental)

keyd can apply extra remaps only when a specific app is focused, via
`keyd-application-mapper` and `keyd/app.conf` (installed to
`~/.config/keyd/app.conf`). The bundled example makes `;` → `^` and `'` → `_`
while **LyX** is focused.

This is **experimental** and has extra requirements on GNOME/Wayland:

1. **GNOME extension** (the mapper needs it to read the active window). For
   GNOME 45+ the UUID is `keyd@keyd.rvaiya.github.com`:

   ```bash
   rm -rf ~/.local/share/gnome-shell/extensions/keyd@keyd.rvaiya.github.com
   mkdir -p ~/.local/share/gnome-shell/extensions
   ln -s /usr/share/keyd/gnome-extension-45 \
         ~/.local/share/gnome-shell/extensions/keyd@keyd.rvaiya.github.com
   # log out / back in, then:
   gnome-extensions enable keyd@keyd.rvaiya.github.com
   ```

   (On GNOME 42–44 use `/usr/share/keyd/gnome-extension` and UUID `keyd`.)

2. **keyd socket access.** The mapper talks to keyd over `/var/run/keyd.socket`
   (`root:keyd`), so your user must be in the `keyd` group:

   ```bash
   sudo usermod -aG keyd "$USER"   # then log out / back in
   ```

3. **Run the mapper** in your session:

   ```bash
   bash scripts/keyd_ctl.sh app-test    # foreground, -v: logs active window
   bash scripts/keyd_ctl.sh app-start   # background
   bash scripts/keyd_ctl.sh app-stop
   ```

   Use `app-test` and focus your target app to discover its window class. If the
   logged class isn't `lyx`, edit the `[lyx]` section header in `keyd/app.conf`.

---

## Regenerating the Lean Unicode symbols

`lean-symbols/unicode-math-symbols.yml` is generated from the Lean 4 VS Code
abbreviations list. Triggers fire only on `\<name>` followed by **Tab**
(e.g. `\alpha`+`Tab` → α). To rebuild (needs network access):

```bash
cd lean-symbols
python3 generate_mapping.py
```

Add your own symbols (that don't override Lean defaults) in
`lean-symbols/custom_non_overriding_map.yml`.

---

## Troubleshooting tools

| Symptom / task                              | Command                                                              |
| ------------------------------------------- | -------------------------------------------------------------------- |
| Is everything running?                      | `bash scripts/start_espanso_lyx_test_session.sh --status`            |
| keyd service + installed config             | `bash scripts/keyd_ctl.sh status`                                    |
| keyd daemon logs                            | `sudo journalctl -u keyd -n 50 --no-pager`                           |
| Did `Ctrl+Super+E` actually fire keyd?      | `tail -n 20 /tmp/espanso-keyd-cmd.log`                               |
| What the toggle script did (as your user)   | `tail -n 20 /tmp/espanso-toggle-mode.log`                            |
| espanso worker status                       | `espanso status`                                                     |
| Loaded matches                              | `espanso match list`                                                 |
| ydotool socket present / owned by you       | `ls -l /tmp/.ydotool_socket`                                         |
| Reload keyd after editing `keyd/default.conf` | `bash scripts/keyd_ctl.sh reload`                                  |
| Per-app mapper: window detected / socket    | `bash scripts/keyd_ctl.sh app-test`                                  |
| Are you in the `keyd` group?                | `id \| grep keyd`                                                    |

**Common pitfalls (and the fixes baked into these scripts):**

- **espanso stops after the first expansion / after pressing Caps Lock.** Caused
  by GNOME-Tweaks Caps↔Ctrl remap fighting espanso's EVDEV grab. Fix: do the
  remap in **keyd** (this repo) and disable the Tweaks swap. Also keep
  `toggle_key: OFF`.
- **espanso sees no keys when keyd is running.** keyd grabs the physical keyboard
  and exposes a virtual one. Start espanso **after** keyd
  (`start_espanso_lyx_test_session.sh` checks this).
- **`ydotool: Permission denied` / socket owned by root.** Don't run `ydotoold`
  under sudo. `start_ydotoold.sh` creates a user-owned socket and you must be in
  the `input` group.
- **LyX hotstrings stop doing key actions (e.g. `jej` no longer sends Ctrl+M)
  after a logout.** `ydotoold` is a session process and dies on logout; restart
  it with `bash scripts/start_espanso_lyx_test_session.sh`. Cursor keys and
  fallbacks still use ydotool; paste and combos prefer **keyd** (`keyd do …`).
- **`jej` paste inconsistent / nothing inserted.** Paste uses `wl-copy` then
  `keyd do C-v` (same keyboard path as a real Ctrl+V). Reload keyd after editing
  `keyd/default.conf` (`bash scripts/keyd_ctl.sh reload`). You must be in the
  `keyd` group (`id | grep keyd`). Test: focus LyX, run
  `wl-copy -n <<< '\\ensuremath{}' && keyd do C-v`. Fallback order: F24 (mapped
  to `C-v` in keyd) via ydotool, then ydotool Ctrl+V, then ydotool type.
  Debug: `ESPANSO_LYX_DEBUG=1` and `tail /tmp/espanso_lyx_debug.log`.
- **Per-app remap: "Failed to connect to /var/run/keyd.socket".** Your user is
  not in the `keyd` group; run `sudo usermod -aG keyd "$USER"` and log out/in.
- **Per-app remap: "extension doesn't appear to be running".** Install + enable
  the keyd GNOME extension (see the per-application section), then re-login.
- **`Ctrl+Super+E` does nothing.** keyd runs `command()` as **root** with a
  minimal environment (no `HOME`, restricted `PATH`). The wrapper at
  `/usr/local/bin/espanso-toggle-mode` sets `PATH`/`LINUXSHORTCUTS_ROOT`, the
  script provides a `HOME` fallback, then re-execs as your user via `runuser`.
  Use `/tmp/espanso-keyd-cmd.log` to confirm keyd is firing the command at all.

**Fallback toggle (no keyd command).** If you prefer GNOME to own the shortcut:

```bash
bash scripts/gnome_shortcut_setup.sh           # register Ctrl+Super+E in GNOME
bash scripts/gnome_shortcut_setup.sh --status
bash scripts/gnome_shortcut_setup.sh --remove
```

If you use the GNOME shortcut, remove the `[control+meta] e = command(...)` line
from `keyd/default.conf` and reload keyd so the two don't collide.

---

## Repository layout

```
espanso-lyx-test.yml              # LyX hotstring matches (generated from espanso_lyx_hotstrings_data.py)
keyd/default.conf                 # keyd remap config (installed to /etc/keyd/)
keyd/app.conf                     # per-app remaps (installed to ~/.config/keyd/)
lean-symbols/
  generate_mapping.py             # builds the Unicode symbol YAML from Lean data
  custom_non_overriding_map.yml   # your extra symbols
  unicode-math-symbols.yml        # generated Lean Unicode matches
scripts/
  start_espanso_lyx_test_session.sh  # one-command start/stop/status
  espanso_lyx_deploy_test.sh         # deploys LyX matches + handler, (re)starts espanso
  espanso_lyx_hotstring_handler.py   # espanso script: applies hotstrings via ydotool
  espanso_lyx_hotstrings_data.py     # LyX hotstring definitions (edit this)
  gen_espanso_lyx_hotstrings.py      # regenerates espanso-lyx-test.yml from the data file
  espanso_toggle_mode.sh             # lyx <-> unicode mode switch (+ notify)
  keyd_ctl.sh                        # install/start/stop/reload/status keyd
  start_ydotoold.sh                  # user-owned ydotoold socket
  gnome_shortcut_setup.sh            # optional GNOME shortcut fallback
  espanso_lyx_test.sh                # guided espanso install helper (Fedora)
Remap.ahk                         # original Windows AutoHotkey reference
```
