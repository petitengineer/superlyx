# Linux shortcut experiments (GNOME + Wayland)

Scripts to test the two hardest pieces of porting `Remap.ahk`: **LyX focus detection** and **Space-as-leader hotstrings**.

> **Note:** You asked about “Wayland” as the active window; these scripts detect **LyX** (and report whether your session is Wayland). Wayland is the display protocol, not an application window.

## Fedora packages

Install once:

```bash
sudo dnf install xdotool xprop python3-evdev libnotify
```

Optional (for `--inject` in the space test):

```bash
sudo dnf install ydotool
sudo systemctl enable --now ydotool   # Fedora unit name (runs ydotoold)
sudo usermod -aG input "$USER"
# log out and back in after usermod
```

`python3-evdev` lets the space test read the keyboard. Reading usually works for users in the `input` group; **grabbing** the keyboard (`--grab`) needs that group or root.

## 1. Is LyX the active window?

### Setup (required for your Flatpak LyX on Wayland)

LyX reports **Qt on platform wayland** — xdotool cannot see it when LyX is focused.
GNOME **Shell.Eval** often returns `(false, '')` (blocked). Use **AT-SPI** instead:

```bash
sudo dnf install python3-pyatspi at-spi2-core python3-evdev libnotify
sudo usermod -aG input "$USER"   # read keyboard — log out/in afterward
gsettings set org.gnome.desktop.interface toolkit-accessibility true
```

Verify keyboard access: `groups | grep input` and `python3 scripts/lyx_space_leader_test.py --list-devices`

If everything shows `[NO ACCESS]`, log out/in after `usermod`. Quick test without re-login:

`sg input -c 'python3 scripts/lyx_space_leader_test.py --notify -v'`

Use a real path like `/dev/input/event3` from `--list-devices` — not the literal `eventN`.

Log out/in if focus detection still fails. For Flatpak LyX, if AT-SPI still empty:

```bash
flatpak override --user org.lyx.LyX --talk-name=org.a11y.Bus
```

### You do not need the terminal focused

```bash
cd "/home/Jonny/Documents/Shared Documents/University/M3S3/LinuxShortcuts"
python3 scripts/check_lyx_focus.py --watch --log /tmp/lyx-focus.log --notify &
```

Switch LyX ↔ browser several times, then:

```bash
cat /tmp/lyx-focus.log
```

The watcher logs when the **focus signature** changes (not only when LyX verdict flips).

**One-shot:**

```bash
python3 scripts/check_lyx_focus.py
```

**List what AT-SPI sees (debug):**

```bash
python3 scripts/check_lyx_focus.py --diagnose
```

Look for an entry like `'lyx'` while LyX is focused.

Optional probes:

```bash
python3 scripts/check_lyx_focus.py --gnome-eval   # compare Shell.Eval (often blocked)
python3 scripts/check_lyx_focus.py --xdotool    # XWayland only
```

**Shell-only quick check:**

```bash
bash scripts/check_lyx_focus.sh
```

### Why your log showed `(false, '')` and never changed

- `(false, '')` means **Shell rejected the JavaScript** — not “LyX unfocused”. The old script treated that as success.
- Watch mode only logged when the **verdict** changed; if it stayed `False`, swapping LyX produced **no new lines**. The script now logs on **focus signature** changes.

### What to look for

| Method | Your LyX (Flatpak, Wayland) |
|--------|------------------------------|
| **atspi** | Primary — should show `app_name` containing LyX |
| `gnome_shell_*` | Usually blocked; use `--gnome-eval` to compare |
| `xdotool+xprop` | Only when an **XWayland** app is focused (e.g. Terminal), not LyX |

## 2. Hotstring only while Space is held (LyX focus required)

Combines AT-SPI LyX detection with space-leader hotstrings:

```bash
PYTHONUNBUFFERED=1 python3 scripts/lyx_space_leader_test.py --notify -v > /tmp/lyx-space-leader.log 2>&1 &
```

By default this listens on **all keyboards** (Keychron, MCHOSE, laptop, USB plugs).
New keyboards are picked up automatically unless you pass `--no-hotplug`.
Use `--device /dev/input/eventN` only to limit to one device.

- In **LyX**: hold **Space**, press **e** → notification `LyX hotstring: space+'e'`
- In **Terminal/other**: hold Space → ignored (use `-v` to see why in the log)

Compare without LyX gate (fires everywhere):

```bash
python3 scripts/lyx_space_leader_test.py --ignore-lyx-check --notify -v
```

Background log:

```bash
python3 scripts/lyx_space_leader_test.py --notify -v > /tmp/lyx-space-leader.log 2>&1 &
```

Shared focus module: `scripts/lyx_focus.py` (used by `check_lyx_focus.py` and `lyx_space_leader_test.py`).

## 3. Real hotstrings in LyX (e and eq)

Port of `Remap.ahk` space-leader actions with injection:

| Sequence (hold Space, type, release) | Action |
|--------------------------------------|--------|
| `e` | Ctrl+M, paste `\ensuremath{}`, Left |
| `eq` | paste `\equiv` |

Requires `ydotool` (daemon `ydotoold`) and `wl-clipboard` for paste (`wl-copy` + Right Ctrl+V):

```bash
sudo dnf install ydotool wl-clipboard
sudo systemctl enable --now ydotool   # not ydotoold — that unit does not exist on Fedora
```

**Socket / permission denied:** On Fedora, `sudo ydotoold ... --socket-own=...` often still leaves `/tmp/.ydotool_socket` as **root:root**, so your user cannot connect. Start the daemon **as your user** (requires `input` group + re-login):

```bash
chmod +x scripts/start_ydotoold.sh
./scripts/start_ydotoold.sh
# adds: export YDOTOOL_SOCKET=/tmp/.ydotool_socket  (put in ~/.bashrc)
```

Stop: `./scripts/start_ydotoold.sh --stop`

If you are not in `input` yet: `sg input -c './scripts/start_ydotoold.sh'`

The system unit `ydotool.service` runs as root; for daily use prefer the script above or a user systemd unit. See [Fedora ydotool discussion](https://discussion.fedoraproject.org/t/ydotool-not-working-on-fedora-40/114333).

**Dry-run** (match only, no injection):

```bash
PYTHONUNBUFFERED=1 python3 scripts/lyx_hotstring_test.py --dry-run --notify -v
```

**Recommended test** (listen-only: keys always reach LyX; on Space-up, hotstring chars are backspaced then replaced):

```bash
export YDOTOOL_SOCKET=/tmp/.ydotool_socket
PYTHONUNBUFFERED=1 python3 scripts/lyx_hotstring_test.py --notify -v
```

In LyX: hold Space (grabbed — Space does not reach LyX), type `e` or `eq` (forwarded into LyX), release Space.  
Empty release → one space. Hotstring match → no space, replacement runs. Script preloads clipboard at startup.

In LyX: hold Space, type `eq`, release Space → should insert `\equiv`.  
Hold Space, type `e`, release Space → math inset + `\ensuremath{}` + cursor left.

### Known issues (WIP)

Hotstring **matching** works (Space leader + LyX focus gate). **Injection** is not reliable yet.

Typical log when firing `e` on Space release:

```text
[/dev/input/event16] [space UP]
[/dev/input/event16] >>> hotstring 'e' -> \ensuremath{} (e0) (on Space release)
[/dev/input/event16] [inject FAILED] timeout (1.5s): /usr/bin/wl-copy -n
```

- `wl-copy` often hangs or times out from the script (works manually in some terminals only).
- Hotstring actions feel **slow** after Space-up (grab/ungrab + ydotool + clipboard).

### TODO

- [ ] Fix clipboard paste (`wl-copy` / DBus session) or alternative paste path
- [ ] Reduce Space-up → inject latency
- [ ] **Caps Lock** toggles equation / space-leader mode on/off (like `Remap.ahk`)
- [ ] Evaluate alternatives to ydotool+evdev grab: e.g. **Kanata**, **keyd**, **cosmic-keyboard**, GNOME Shell extension, **AutoKey**, **espanso**

## 5. Hawck + espanso (space leader prototype)

Hawck handles **Space down/up** and toggles espanso; espanso does fast clipboard paste.

**Install Hawck:**

```bash
bash scripts/hawck_install.sh
# log out/in after hawck-user-setup
```

**Deploy test script:**

```bash
bash scripts/hawck_space_leader_test.sh --start
```

**Test in LyX:** Space tap → one space. Space + `e` + release → `\ensuremath{}`. Space + `eq` + release → `\equiv`.

Stop: `bash scripts/hawck_space_leader_test.sh --stop`

## 4. Hotstring only while Space is held (no LyX check)

**Listen-only** (keys still go to the focused app — safest first test):

```bash
python3 scripts/space_leader_test.py
```

Hold **Space**, press **e**, release Space. You should see a desktop notification; LyX will still receive the keys.

**Grab mode** (Space/e may not reach apps — closer to AutoHotkey):

```bash
python3 scripts/space_leader_test.py --grab
```

**Different trigger letter:**

```bash
python3 scripts/space_leader_test.py --hotstring-key a
```

**List keyboards** if the wrong device is chosen:

```bash
python3 -c "from evdev import list_devices, InputDevice; [print(p, InputDevice(p).name) for p in list_devices()]"
python3 scripts/space_leader_test.py --device /dev/input/eventN
```

Press **ESC** to quit the space test.

## Suggested test order

1. Open LyX, run `check_lyx_focus.py` — note which methods report `is_lyx=True`.
2. Focus a browser, run again — verdict should be false.
3. Run `space_leader_test.py` from a terminal; hold Space + **e** — confirm notification.
4. If listen-only works, retry with `--grab` (after `input` group + re-login).

## Next steps (not in these scripts yet)

- Gate space leader on LyX focus (combine both scripts).
- Caps Lock equation-mode toggle + on-screen indicator.
- Port hotstring table and capital-letter suffix (`e0` vs `E1`) from `Remap.ahk`.
