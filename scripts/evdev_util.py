"""
Helpers for opening keyboard evdev devices (requires 'input' group on Fedora).
"""

from __future__ import annotations

import grp
import os
import re
import select
import sys
import time
from collections.abc import Callable
from pathlib import Path

try:
    from evdev import InputDevice, ecodes, list_devices
except ImportError:
    list_devices = None  # type: ignore
    InputDevice = None  # type: ignore
    ecodes = None  # type: ignore

PROC_INPUT = Path("/proc/bus/input/devices")

INPUT_GROUP_HELP = """
Cannot read keyboard devices (/dev/input/event*).

Fix (once):
  sudo usermod -aG input $USER
  # then log out of GNOME completely and log back in

Quick test WITHOUT logging out (one shell only):
  sg input -c 'python3 scripts/lyx_space_leader_test.py --notify -v'

Verify after re-login:
  groups | grep input
  python3 scripts/lyx_space_leader_test.py --list-devices

Use a REAL device path from --list-devices, e.g. /dev/input/event3
(not the literal letters eventN — that was only a placeholder in docs).
"""


def user_in_input_group() -> bool:
    try:
        gid = grp.getgrnam("input").gr_gid
    except KeyError:
        return False
    return gid in os.getgroups()


def input_group_membership_mismatch() -> str | None:
    """Detect usermod done but session still missing supplementary group 'input'."""
    try:
        entry = grp.getgrnam("input")
    except KeyError:
        return None
    login = os.environ.get("USER") or os.environ.get("LOGNAME") or ""
    if login and login in entry.gr_mem and entry.gr_gid not in os.getgroups():
        return (
            f"User {login!r} is in /etc/group 'input' but this session does not have it yet.\n"
            "GNOME lock screen (Super+L) is not always a full logout.\n"
            "Try: full Sign Out, reboot, or:  sg input -c 'python3 scripts/lyx_space_leader_test.py ...'"
        )
    return None


def _parse_proc_input_devices() -> dict[str, str]:
    """
    Map /dev/input/eventX -> description from /proc/bus/input/devices.
    Readable without membership in group 'input'.
    """
    mapping: dict[str, str] = {}
    if not PROC_INPUT.is_file():
        return mapping

    text = PROC_INPUT.read_text(encoding="utf-8", errors="replace")
    name = ""

    def flush_block(block: str) -> None:
        block_name = ""
        kbd_events: list[str] = []
        other_events: list[str] = []
        for line in block.splitlines():
            if line.startswith("N: Name="):
                m = re.search(r'Name="([^"]*)"', line)
                block_name = m.group(1) if m else line
            elif line.startswith("H: Handlers="):
                parts = line.split("Handlers=")[-1].split()
                events = [p for p in parts if p.startswith("event")]
                if "kbd" in parts:
                    kbd_events.extend(events)
                else:
                    other_events.extend(events)
        for ev in kbd_events:
            mapping[f"/dev/input/{ev}"] = f"[keyboard] {block_name}"
        for ev in other_events:
            if f"/dev/input/{ev}" not in mapping:
                mapping[f"/dev/input/{ev}"] = block_name

    block_lines: list[str] = []
    for line in text.splitlines():
        if line.strip() == "":
            if block_lines:
                flush_block("\n".join(block_lines))
                block_lines = []
        else:
            block_lines.append(line)
    if block_lines:
        flush_block("\n".join(block_lines))
    return mapping


def _event_nodes_on_disk() -> list[Path]:
    return sorted(Path("/dev/input").glob("event*"))


def list_device_candidates() -> list[tuple[str, str, bool, bool]]:
    """Return (path, description, readable, likely_keyboard)."""
    proc_map = _parse_proc_input_devices()
    rows: list[tuple[str, str, bool, bool]] = []
    seen: set[str] = set()

    if list_devices is not None:
        for path in list_devices():
            seen.add(path)
            desc = proc_map.get(path, "")
            likely_kb = "[keyboard]" in desc or "keyboard" in desc.lower()
            try:
                dev = InputDevice(path)
                name = dev.name or "?"
                dev.close()
                label = name if not desc else f"{name} — {desc}"
                rows.append((path, label, True, likely_kb))
            except OSError as exc:
                rows.append((path, desc or str(exc), False, likely_kb))

    for node in _event_nodes_on_disk():
        path = str(node)
        if path in seen:
            continue
        desc = proc_map.get(path, "(permission denied)")
        likely_kb = "[keyboard]" in desc
        readable = os.access(path, os.R_OK)
        rows.append((path, desc, readable, likely_kb))

    return rows


def print_device_list() -> None:
    in_group = user_in_input_group()
    print(f"Member of group 'input' (this session): {in_group}")
    mismatch = input_group_membership_mismatch()
    if mismatch:
        print(f"\n{mismatch}\n")
    print()
    print("Input devices:\n")
    rows = list_device_candidates()
    if not rows:
        print("  (none under /dev/input/)")
    keyboards: list[str] = []
    for path, name, readable, likely_kb in rows:
        flag = "ok" if readable else "NO ACCESS"
        hint = "  <-- likely keyboard" if likely_kb and not readable else ""
        if likely_kb and readable:
            keyboards.append(path)
        print(f"  [{flag}] {path}\n         {name}{hint}")

    print()
    if keyboards:
        print("Default mode listens on ALL accessible keyboards above.")
        print("Optional single device: --device /dev/input/eventN")
    elif not in_group:
        print(INPUT_GROUP_HELP)
    else:
        print("No keyboard flagged in /proc/bus/input/devices; try each [ok] event device.")


def _is_excluded_input_device(name: str) -> bool:
    """Skip virtual/injection devices we must not listen to."""
    lower = name.lower()
    if "ydotool" in lower:
        return True
    return False


def _device_has_key_capability(path: str) -> bool:
    """True if evdev node looks like a keyboard (has KEY_SPACE), not a mouse."""
    if InputDevice is None or ecodes is None:
        return False
    try:
        dev = InputDevice(path)
        caps = dev.capabilities()
        name = dev.name or ""
        dev.close()
    except OSError:
        return False
    if _is_excluded_input_device(name):
        return False
    key_caps = caps.get(ecodes.EV_KEY, ())
    if ecodes.KEY_SPACE not in key_caps:
        return False
    # Exclude pure mice that expose a few keys
    if "mouse" in name.lower() and "keyboard" not in name.lower():
        if ecodes.BTN_LEFT in caps.get(ecodes.EV_KEY, ()):
            return False
    return True


def discover_keyboard_paths() -> list[tuple[str, str]]:
    """Return [(path, name), ...] for all readable keyboard-like evdev nodes."""
    if list_devices is None:
        return []

    found: list[tuple[str, str]] = []
    for path in sorted(list_devices()):
        if not _device_has_key_capability(path):
            continue
        try:
            dev = InputDevice(path)
            name = dev.name or path
            dev.close()
            found.append((path, name))
        except OSError:
            continue
    return found


def grab_devices(devices: dict[str, InputDevice]) -> tuple[list[str], int]:
    """Exclusive grab. Returns (error messages, count grabbed)."""
    failed: list[str] = []
    ok = 0
    for path, dev in devices.items():
        try:
            dev.grab()
            ok += 1
        except OSError as exc:
            failed.append(f"{path}: {exc}")
    return failed, ok


def ungrab_devices(devices: dict[str, InputDevice]) -> None:
    for dev in devices.values():
        try:
            dev.ungrab()
        except OSError:
            pass


def open_keyboards(paths: list[str], grab: bool = False) -> dict[str, InputDevice]:
    opened: dict[str, InputDevice] = {}
    for path in paths:
        try:
            dev = InputDevice(path)
            if grab:
                dev.grab()
            opened[path] = dev
        except OSError as exc:
            print(f"Skipping {path}: {exc}", flush=True)
    return opened


def read_loop_keyboards(
    devices: dict[str, InputDevice],
    on_event: Callable[[str, object], None],
    *,
    poll_interval: float = 0.5,
    discover: Callable[[], list[tuple[str, str]]] | None = None,
    grab: bool = False,
    on_device_opened: Callable[[str, InputDevice], None] | None = None,
) -> None:
    """
    Read key events from every open keyboard; optionally hot-plug new ones.
    on_event(path, evdev_event) for EV_KEY events only (caller filters).
    """
    while True:
        if discover:
            for path, name in discover():
                if path not in devices:
                    try:
                        dev = InputDevice(path)
                        devices[path] = dev
                        print(f"Keyboard connected: {name} ({path})", flush=True)
                        if grab:
                            try:
                                dev.grab()
                            except OSError as exc:
                                print(f"Could not grab {path}: {exc}", flush=True)
                        if on_device_opened:
                            on_device_opened(path, dev)
                    except OSError as exc:
                        print(f"Could not open {path}: {exc}", flush=True)

        if not devices:
            time.sleep(poll_interval)
            continue

        fd_map = {dev.fd: path for path, dev in devices.items()}
        try:
            ready, _, _ = select.select(fd_map.keys(), [], [], poll_interval)
        except (ValueError, OSError):
            time.sleep(poll_interval)
            continue

        for fd in ready:
            path = fd_map[fd]
            dev = devices[path]
            try:
                for event in dev.read():
                    on_event(path, event)
            except OSError as exc:
                print(f"Lost device {path}: {exc}", flush=True)
                try:
                    dev.close()
                except OSError:
                    pass
                devices.pop(path, None)


def pick_keyboard(explicit: str | None = None) -> str:
    if explicit:
        if "eventN" in explicit or explicit.endswith("eventN"):
            sys.exit(
                "Error: /dev/input/eventN is a documentation placeholder, not a real file.\n"
                "Run:  python3 scripts/lyx_space_leader_test.py --list-devices\n"
                "Then use an actual path such as /dev/input/event3"
            )
        if not Path(explicit).exists():
            sys.exit(f"Device not found: {explicit}")
        if not os.access(explicit, os.R_OK):
            print(INPUT_GROUP_HELP, file=sys.stderr)
            sys.exit(f"No read permission on {explicit}")
        return explicit

    if list_devices is None:
        sys.exit("Install evdev: sudo dnf install python3-evdev")

    devices = list_devices()
    candidates: list[tuple[str, str]] = []

    for path in devices:
        try:
            dev = InputDevice(path)
            name = dev.name or ""
            dev.close()
        except OSError:
            continue
        if "keyboard" in name.lower() or "Keyboard" in name:
            candidates.append((path, name))

    # Deprecated for multi-keyboard default; keep for scripts that need one path.
    found = discover_keyboard_paths()
    if found:
        return found[0][0]

    print(INPUT_GROUP_HELP, file=sys.stderr)
    print_device_list()
    sys.exit(1)


def resolve_keyboards(
    explicit: str | None,
    *,
    grab: bool = False,
    no_hotplug: bool = False,
) -> tuple[dict[str, InputDevice], bool]:
    """
    Return (devices dict, uses_hotplug).
    Default: all keyboards. --device: single keyboard only.
    """
    if explicit:
        path = pick_keyboard(explicit)
        dev = InputDevice(path)
        if grab:
            dev.grab()
        return {path: dev}, False

    pairs = discover_keyboard_paths()
    if not pairs:
        print(INPUT_GROUP_HELP, file=sys.stderr)
        print_device_list()
        sys.exit(1)

    print("Listening on keyboards:", flush=True)
    for path, name in pairs:
        print(f"  {path}  ({name})", flush=True)
    print(flush=True)

    devices = open_keyboards([p for p, _ in pairs], grab=grab)
    if not devices:
        sys.exit("No keyboards could be opened.")
    return devices, not no_hotplug
