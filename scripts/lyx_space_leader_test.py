#!/usr/bin/env python3
"""
Test: space-held hotstring ONLY when LyX is the focused application.

Listens on ALL keyboards by default (including USB keyboards you plug in later).
Use --device only to restrict to one evdev node.

  PYTHONUNBUFFERED=1 python3 lyx_space_leader_test.py --notify -v > /tmp/lyx-space-leader.log 2>&1 &
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from evdev_util import (  # noqa: E402
    discover_keyboard_paths,
    print_device_list,
    read_loop_keyboards,
    resolve_keyboards,
)
from lyx_focus import is_lyx_focused  # noqa: E402

try:
    from evdev import ecodes
except ImportError:
    print("Missing evdev. Install: sudo dnf install python3-evdev", file=sys.stderr)
    sys.exit(1)


def notify(title: str, body: str) -> None:
    subprocess.run(["notify-send", title, body], check=False)


LETTER_KEYCODES = {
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


class LyxGatedSpaceLeader:
    def __init__(
        self,
        hotstring_key: str,
        notify_on_fire: bool,
        verbose: bool,
        ignore_lyx_check: bool,
    ) -> None:
        self.hotstring_key = hotstring_key.lower()
        self.notify_on_fire = notify_on_fire
        self.verbose = verbose
        self.ignore_lyx_check = ignore_lyx_check
        self.space_down = False
        self.leader_armed = False
        self.triggered_this_hold = False
        self.lyx_at_space_down = False

    def _log(self, msg: str) -> None:
        if self.verbose:
            print(msg, flush=True)

    def _lyx_focus_now(self) -> tuple[bool, dict]:
        if self.ignore_lyx_check:
            return True, {"ok": True, "is_lyx": True, "app_name": "(check disabled)"}
        return is_lyx_focused()

    def handle(self, keycode: int, value: int, source: str = "") -> None:
        if keycode == ecodes.KEY_ESC and value == 1:
            print("\nESC — exiting.", flush=True)
            raise KeyboardInterrupt

        prefix = f"[{source}] " if source else ""

        if keycode != ecodes.KEY_SPACE:
            ch = LETTER_KEYCODES.get(keycode)
            if ch is None or not self.leader_armed:
                return
            if value != 1 or self.triggered_this_hold:
                return

            lyx_now, info = self._lyx_focus_now()
            if not lyx_now:
                self._log(
                    f"{prefix}[ignored] space+{ch!r} — LyX not focused "
                    f"({info.get('method')}: {info.get('wm_class') or info.get('other_app') or info.get('app_name', '?')})"
                )
                return

            if ch == self.hotstring_key:
                self._fire_hotstring(ch, info, prefix)
                self.triggered_this_hold = True
            else:
                self._log(
                    f"{prefix}[ignored] space+{ch!r} — not hotstring key {self.hotstring_key!r}"
                )
            return

        if value == 1:
            lyx, info = self._lyx_focus_now()
            self.lyx_at_space_down = lyx
            self.space_down = True
            if lyx:
                self.leader_armed = True
                self.triggered_this_hold = False
                self._log(
                    f"{prefix}[space DOWN] leader armed in LyX "
                    f"({info.get('app_name')!r}) — press {self.hotstring_key!r}"
                )
            else:
                self.leader_armed = False
                self._log(
                    f"{prefix}[space DOWN] ignored — not LyX "
                    f"({info.get('method')}: {info.get('wm_class') or info.get('other_app') or info.get('detail', '?')!r})"
                )
        elif value == 0:
            if self.leader_armed and not self.triggered_this_hold and self.lyx_at_space_down:
                self._log(f"{prefix}[space UP] would send normal space in LyX (no hotstring)")
            self.space_down = False
            self.leader_armed = False
            self.lyx_at_space_down = False

    def _fire_hotstring(self, ch: str, info: dict, prefix: str) -> None:
        app = info.get("app_name", "lyx")
        via = info.get("method", "?")
        detail = info.get("wm_class") or info.get("app_name") or info.get("signature", "?")
        msg = f"LyX hotstring: space+{ch!r} [{via}: {detail}]"
        print(f"\n{prefix}>>> {msg}\n", flush=True)
        if self.notify_on_fire:
            notify("LyX space leader", msg)


def run(
    devices: dict,
    leader: LyxGatedSpaceLeader,
    trace_keys: bool,
    hotplug: bool,
    grab: bool,
) -> None:
    print(f"Hotstring key: {leader.hotstring_key!r}", flush=True)
    print(f"LyX check: {not leader.ignore_lyx_check}", flush=True)
    print(f"Hot-plug new keyboards: {hotplug}", flush=True)
    print("In LyX: hold Space, press hotstring key. ESC quits.\n", flush=True)

    def on_event(path: str, event) -> None:
        if event.type != ecodes.EV_KEY:
            return
        if trace_keys and event.value == 1:
            try:
                keyname = ecodes.KEY[event.code]
            except KeyError:
                keyname = event.code
            print(f"[{path}] [key] {keyname}", flush=True)
        try:
            leader.handle(event.code, event.value, source=path)
        except KeyboardInterrupt:
            raise

    discover = discover_keyboard_paths if hotplug else None
    try:
        read_loop_keyboards(devices, on_event, discover=discover, grab=grab)
    except KeyboardInterrupt:
        pass
    finally:
        for dev in devices.values():
            try:
                dev.close()
            except OSError:
                pass


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Space leader hotstring gated on LyX focus (all keyboards by default)",
    )
    parser.add_argument(
        "--device",
        help="Single evdev device only (default: all keyboards)",
    )
    parser.add_argument("--list-devices", action="store_true")
    parser.add_argument("--grab", action="store_true")
    parser.add_argument("--hotstring-key", default="e")
    parser.add_argument("--notify", action="store_true")
    parser.add_argument("-v", "--verbose", action="store_true")
    parser.add_argument("--ignore-lyx-check", action="store_true")
    parser.add_argument("--trace-keys", action="store_true")
    parser.add_argument(
        "--no-hotplug",
        action="store_true",
        help="Do not watch for keyboards plugged in after start",
    )
    args = parser.parse_args()

    if args.list_devices:
        print_device_list()
        return 0

    devices, hotplug = resolve_keyboards(
        args.device,
        grab=args.grab,
        no_hotplug=args.no_hotplug,
    )
    leader = LyxGatedSpaceLeader(
        hotstring_key=args.hotstring_key,
        notify_on_fire=args.notify,
        verbose=args.verbose,
        ignore_lyx_check=args.ignore_lyx_check,
    )
    run(devices, leader, trace_keys=args.trace_keys, hotplug=hotplug, grab=args.grab)
    return 0


if __name__ == "__main__":
    sys.exit(main())
