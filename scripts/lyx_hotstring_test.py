#!/usr/bin/env python3
"""
LyX space-leader hotstrings (port of Remap.ahk).

While Space is held in LyX the keyboard is grabbed so Space never reaches LyX.
Letters are forwarded with ydotool so you still see what you type.
On Space release:
  - empty buffer → insert one Space
  - hotstring match → delete buffered letters, run action (no Space)
  - no match → buffered letters stay, no Space

  PYTHONUNBUFFERED=1 python3 lyx_hotstring_test.py --notify -v
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

try:
    from evdev import InputDevice, ecodes
except ImportError:
    print("Missing evdev: sudo dnf install python3-evdev", file=sys.stderr)
    sys.exit(1)

from evdev_util import (  # noqa: E402
    discover_keyboard_paths,
    grab_devices,
    print_device_list,
    read_loop_keyboards,
    resolve_keyboards,
    ungrab_devices,
)
from lyx_focus import is_lyx_focused  # noqa: E402
from lyx_inject import (  # noqa: E402
    backspace,
    hotstring_e,
    hotstring_eq,
    preload_clipboards,
    tap_space,
    type_char,
    ydotool_available,
    ydotool_socket_hint,
)

# Longest match first (eq before e).
HOTSTRINGS: dict[str, tuple[str, object]] = {
    "eq": ("\\equiv (eq0)", hotstring_eq),
    "e": ("\\ensuremath{} (e0)", hotstring_e),
}

CLIPBOARD_PRELOAD = [r"\ensuremath{}", r"\equiv"]

LETTER_KEYCODES: dict[int, str] = {
    getattr(ecodes, f"KEY_{c.upper()}"): c for c in "abcdefghijklmnopqrstuvwxyz"
}


def notify(title: str, body: str) -> None:
    subprocess.run(["notify-send", title, body], check=False)


class SpaceLeaderHotstrings:
    def __init__(
        self,
        devices: dict[str, InputDevice],
        *,
        dry_run: bool,
        notify_on_fire: bool,
        verbose: bool,
        ignore_lyx_check: bool,
    ) -> None:
        self.devices = devices
        self.dry_run = dry_run
        self.notify_on_fire = notify_on_fire
        self.verbose = verbose
        self.ignore_lyx_check = ignore_lyx_check
        self.leader_armed = False
        self.space_held = False
        self.grabbing = False
        self.buffer = ""
        self.shift_down = False

    def _log(self, msg: str) -> None:
        if self.verbose:
            print(msg, flush=True)

    def _lyx_now(self) -> tuple[bool, dict]:
        if self.ignore_lyx_check:
            return True, {"ok": True, "is_lyx": True}
        return is_lyx_focused()

    def _grab_keyboards(self) -> None:
        if self.dry_run or self.grabbing:
            return
        _failed, n = grab_devices(self.devices)
        self.grabbing = n > 0
        if not self.grabbing:
            self._log("[grab] failed — Space may reach LyX (need input group?)")

    def _ungrab_keyboards(self) -> None:
        if not self.grabbing:
            return
        ungrab_devices(self.devices)
        self.grabbing = False

    def grab_new_device(self, path: str, dev: InputDevice) -> None:
        if not self.grabbing:
            return
        try:
            dev.grab()
        except OSError as exc:
            print(f"[grab] could not grab new device {path}: {exc}", flush=True)

    def _update_shift(self, keycode: int, value: int) -> None:
        if keycode in (ecodes.KEY_LEFTSHIFT, ecodes.KEY_RIGHTSHIFT):
            if value == 1:
                self.shift_down = True
            elif value == 0:
                self.shift_down = False

    def _letter_from_key(self, keycode: int) -> str | None:
        ch = LETTER_KEYCODES.get(keycode)
        if ch is None:
            return None
        return ch.upper() if self.shift_down else ch

    def _match_hotstring(self) -> tuple[str, str, object] | None:
        for seq in sorted(HOTSTRINGS, key=len, reverse=True):
            if self.buffer == seq:
                label, action = HOTSTRINGS[seq]
                return seq, label, action
        return None

    def handle(self, keycode: int, value: int, source: str = "") -> None:
        prefix = f"[{source}] " if source else ""

        if keycode == ecodes.KEY_ESC and value == 1:
            self._ungrab_keyboards()
            print("\nESC — exiting.", flush=True)
            raise KeyboardInterrupt

        self._update_shift(keycode, value)

        if keycode == ecodes.KEY_SPACE:
            if value == 1:
                lyx, _info = self._lyx_now()
                self.leader_armed = lyx
                self.space_held = lyx
                self.buffer = ""
                if lyx:
                    self._grab_keyboards()
                    self._log(
                        f"{prefix}[space DOWN] grabbed — "
                        "type sequence, release Space (empty=space, match=hotstring)"
                    )
                else:
                    self._log(f"{prefix}[space DOWN] ignored (not LyX)")
            elif value == 0:
                if self.space_held:
                    self._log(f"{prefix}[space UP]")
                self.space_held = False
                self._on_space_up(prefix)
            return

        if not self.leader_armed or not self.space_held or value != 1:
            return

        ch = self._letter_from_key(keycode)
        if ch is None:
            return

        self.buffer += ch
        self._log(f"{prefix}[buffer] {self.buffer!r}")
        if not self.dry_run and self.grabbing:
            try:
                type_char(ch)
            except Exception as exc:
                print(f"{prefix}[forward FAILED] {exc}", flush=True)

    def _on_space_up(self, prefix: str) -> None:
        try:
            if not self.leader_armed:
                return

            # Release grab before ydotool injects into LyX.
            self._ungrab_keyboards()

            lyx, _info = self._lyx_now()
            if not lyx:
                self._log(f"{prefix}[space UP] not LyX — buffer {self.buffer!r} ignored")
                return

            if not self.buffer:
                self._log(f"{prefix}[space UP] empty buffer — inserting space")
                if not self.dry_run:
                    try:
                        tap_space()
                    except Exception as exc:
                        print(f"{prefix}[space insert FAILED] {exc}", flush=True)
                return

            match = self._match_hotstring()
            if match is None:
                self._log(f"{prefix}[space UP] no hotstring for {self.buffer!r} — text kept")
                return

            seq, label, action = match
            msg = f"hotstring {seq!r} -> {label} (on Space release)"
            print(f"\n{prefix}>>> {msg}\n", flush=True)

            if self.notify_on_fire:
                notify("LyX hotstring", msg)

            if self.dry_run:
                self._log(f"{prefix}[dry-run] would backspace {len(self.buffer)} then inject")
                return

            try:
                backspace(len(self.buffer))
                action()
                self._log(f"{prefix}[inject] ok")
            except Exception as exc:
                print(f"{prefix}[inject FAILED] {exc}", flush=True)
                if self.notify_on_fire:
                    notify("LyX hotstring FAILED", str(exc))
        finally:
            self._ungrab_keyboards()
            self.leader_armed = False
            self.space_held = False
            self.buffer = ""
            self.shift_down = False


def main() -> int:
    parser = argparse.ArgumentParser(description="LyX space-leader hotstrings with injection")
    parser.add_argument("--device", help="Single keyboard device (default: all)")
    parser.add_argument("--list-devices", action="store_true")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Match only; no grab, forward, or inject",
    )
    parser.add_argument("--notify", action="store_true")
    parser.add_argument("-v", "--verbose", action="store_true")
    parser.add_argument("--ignore-lyx-check", action="store_true")
    parser.add_argument("--no-hotplug", action="store_true")
    parser.add_argument("--trace-keys", action="store_true")
    args = parser.parse_args()

    if args.list_devices:
        print_device_list()
        return 0

    if not args.dry_run and not ydotool_available():
        print(
            "ydotool required for injection. Install: sudo dnf install ydotool\n"
            + ydotool_socket_hint()
            + "\nOr use --dry-run to test matching only.",
            file=sys.stderr,
        )
        return 1

    devices, _hotplug = resolve_keyboards(args.device, grab=False, no_hotplug=args.no_hotplug)

    if not args.dry_run:
        try:
            preload_clipboards(CLIPBOARD_PRELOAD)
            print("Clipboard preloaded for hotstrings.", flush=True)
        except Exception as exc:
            print(f"Warning: clipboard preload failed: {exc}", flush=True)
            print("  Hotstrings will try wl-copy on each fire (slower).", flush=True)
            print("  Test: echo -n 'test' | wl-copy -n && wl-paste", flush=True)

    leader = SpaceLeaderHotstrings(
        devices,
        dry_run=args.dry_run,
        notify_on_fire=args.notify,
        verbose=args.verbose,
        ignore_lyx_check=args.ignore_lyx_check,
    )

    print("Hotstrings (release Space to fire):", flush=True)
    for seq, (label, _) in sorted(HOTSTRINGS.items(), key=lambda x: -len(x[0])):
        print(f"  {seq!r} -> {label}", flush=True)
    print(
        "mode=grab while Space held in LyX (Space blocked; letters forwarded)  "
        f"dry_run={args.dry_run}  LyX check={not args.ignore_lyx_check}\n",
        flush=True,
    )

    def on_event(path: str, event) -> None:
        if event.type != ecodes.EV_KEY:
            return
        if args.trace_keys and event.value == 1:
            try:
                name = ecodes.KEY[event.code]
            except KeyError:
                name = event.code
            print(f"[{path}] {name}", flush=True)
        leader.handle(event.code, event.value, source=path)

    def on_device_opened(path: str, dev: InputDevice) -> None:
        leader.grab_new_device(path, dev)

    discover = None if args.no_hotplug else discover_keyboard_paths
    try:
        read_loop_keyboards(
            devices,
            on_event,
            discover=discover,
            grab=False,
            on_device_opened=on_device_opened,
        )
    except KeyboardInterrupt:
        pass
    finally:
        ungrab_devices(devices)
        for dev in devices.values():
            try:
                dev.close()
            except OSError:
                pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
