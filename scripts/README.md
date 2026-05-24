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
sudo systemctl enable --now ydotoold
sudo usermod -aG input "$USER"
# log out and back in after usermod
```

`python3-evdev` lets the space test read the keyboard. Reading usually works for users in the `input` group; **grabbing** the keyboard (`--grab`) needs that group or root.

## 1. Is LyX the active window?

### Setup (required for your Flatpak LyX on Wayland)

LyX reports **Qt on platform wayland** — xdotool cannot see it when LyX is focused.
GNOME **Shell.Eval** often returns `(false, '')` (blocked). Use **AT-SPI** instead:

```bash
sudo dnf install python3-pyatspi at-spi2-core libnotify
gsettings set org.gnome.desktop.interface toolkit-accessibility true
```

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

## 2. Hotstring only while Space is held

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
