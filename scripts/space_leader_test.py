#!/usr/bin/env python3
"""
Experiment: fire a test "hotstring" only while Space is held.

Default mode listens on the keyboard without grabbing (keys still reach apps).
Use --grab to intercept Space and the next key (requires input group or root).

Example:
  python3 space_leader_test.py
  python3 space_leader_test.py --grab --hotstring-key e
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time

try:
    from evdev import InputDevice, ecodes, list_devices
except ImportError:
    print(
        "Missing Python package 'evdev'.\n"
        "Install on Fedora:  sudo dnf install python3-evdev\n"
        "Or:  pip install --user evdev",
        file=sys.stderr,
    )
    sys.exit(1)


def notify(title: str, body: str) -> None:
    subprocess.run(
        ["notify-send", title, body],
        check=False,
    )


def pick_keyboard() -> str:
    devices = list_devices()
    candidates: list[tuple[str, str]] = []
    for path in devices:
        dev = InputDevice(path)
        name = dev.name or ""
        dev.close()
        if "keyboard" in name.lower() or "Keyboard" in name:
            candidates.append((path, name))

    if not candidates:
        if not devices:
            raise RuntimeError("No input devices found. Are you in the 'input' group?")
        path = devices[0]
        dev = InputDevice(path)
        name = dev.name or path
        dev.close()
        return path

    if len(candidates) == 1:
        return candidates[0][0]

    print("Multiple keyboards found; pick one with --device PATH\n")
    for path, name in candidates:
        print(f"  {path}\n    {name}")
    return candidates[0][0]


class SpaceLeader:
    def __init__(self, hotstring_key: str, grab: bool, inject_test: bool) -> None:
        self.hotstring_key = hotstring_key.lower()
        self.grab = grab
        self.inject_test = inject_test
        self.space_down = False
        self.leader_active = False
        self.triggered_this_hold = False

    def handle(self, keycode: int, value: int) -> None:
        # value: 0 = up, 1 = down, 2 = hold/repeat
        if keycode not in (ecodes.KEY_SPACE, ecodes.KEY_ESC):
            ch = self._keycode_to_char(keycode)
            if ch is None:
                return

            if self.space_down and not self.triggered_this_hold:
                if ch == self.hotstring_key:
                    self._fire_hotstring(ch)
                    self.triggered_this_hold = True
            return

        if keycode == ecodes.KEY_ESC and value == 1:
            print("\nESC pressed — exiting.")
            raise KeyboardInterrupt

        if keycode != ecodes.KEY_SPACE:
            return

        if value == 1:
            self.space_down = True
            self.leader_active = True
            self.triggered_this_hold = False
            print("[space DOWN] leader armed — type", repr(self.hotstring_key))
        elif value == 0:
            if self.leader_active and not self.triggered_this_hold:
                print("[space UP] no hotstring — would send a normal space")
            self.space_down = False
            self.leader_active = False

    def _keycode_to_char(self, keycode: int) -> str | None:
        letter_codes = {
            ecodes.KEY_A: "a",
            ecodes.KEY_B: "b",
            ecodes.KEY_C: "c",
            ecodes.KEY_D: "d",
            ecodes.KEY_E: "e",
            ecodes.KEY_F: "f",
            ecodes.KEY_G: "g",
            ecodes.KEY_H: "h",
            ecodes.KEY_I: "i",
            ecodes.KEY_J: "j",
            ecodes.KEY_K: "k",
            ecodes.KEY_L: "l",
            ecodes.KEY_M: "m",
            ecodes.KEY_N: "n",
            ecodes.KEY_O: "o",
            ecodes.KEY_P: "p",
            ecodes.KEY_Q: "q",
            ecodes.KEY_R: "r",
            ecodes.KEY_S: "s",
            ecodes.KEY_T: "t",
            ecodes.KEY_U: "u",
            ecodes.KEY_V: "v",
            ecodes.KEY_W: "w",
            ecodes.KEY_X: "x",
            ecodes.KEY_Y: "y",
            ecodes.KEY_Z: "z",
        }
        return letter_codes.get(keycode)

    def _fire_hotstring(self, ch: str) -> None:
        msg = f"Hotstring fired: space + {ch!r} (test)"
        print(f"\n>>> {msg}\n")
        notify("Space leader test", msg)
        if self.inject_test:
            subprocess.run(
                ["ydotool", "type", "--key-delay", "20", "HOTSTRING_TEST"],
                check=False,
            )


def run_listen(device_path: str, leader: SpaceLeader) -> None:
    dev = InputDevice(device_path)
    print(f"Listening on: {dev.name} ({device_path})")
    print(f"Session: grab={leader.grab}  hotstring_key={leader.hotstring_key!r}")
    print("Hold Space, press the hotstring key, release Space. Press ESC to quit.\n")

    if leader.grab:
        dev.grab()
        print("Grab active — Space/next key may NOT reach other apps.\n")

    try:
        for event in dev.read_loop():
            if event.type != ecodes.EV_KEY:
                continue
            try:
                leader.handle(event.code, event.value)
            except KeyboardInterrupt:
                break
    finally:
        if leader.grab:
            dev.ungrab()
        dev.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Test space-held hotstring (evdev)")
    parser.add_argument(
        "--device",
        help="Path to keyboard evdev device (e.g. /dev/input/event3)",
    )
    parser.add_argument(
        "--grab",
        action="store_true",
        help="Grab device (suppress keys). Requires input group membership or root.",
    )
    parser.add_argument(
        "--hotstring-key",
        default="e",
        help="Letter that triggers while Space is held (default: e)",
    )
    parser.add_argument(
        "--inject",
        action="store_true",
        help="After hotstring, type test text via ydotool (needs ydotoold)",
    )
    args = parser.parse_args()

    device_path = args.device or pick_keyboard()
    leader = SpaceLeader(
        hotstring_key=args.hotstring_key,
        grab=args.grab,
        inject_test=args.inject,
    )
    run_listen(device_path, leader)
    return 0


if __name__ == "__main__":
    sys.exit(main())
