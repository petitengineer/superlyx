#!/usr/bin/env python3
"""LyX espanso hotstring helper (paste + ydotool cursor keys / LyX commands).

Modes:
  apply <hotstring> <stack_file>
  keys <hotstring>
  pop <stack_file>
  schedule-pop <stack_file>
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))
from espanso_lyx_hotstrings_data import HOTSTRINGS

DEFAULT_YDOTOOL_SOCKET = "/tmp/.ydotool_socket"
KEY_DELAY_MS = 3
PASTE_DELAY_S = 0.25
POP_DELAY_S = 0.2
LYX_CMD_DELAY_S = 0.15
DEBUG_LOG = Path("/tmp/espanso_lyx_debug.log")

# linux/input-event-codes.h
KEY_ESC = 1
KEY_TAB = 15
KEY_ENTER = 28
KEY_BACKSPACE = 14
KEY_SPACE = 57
KEY_LEFT = 105
KEY_RIGHT = 106
KEY_UP = 103
KEY_DOWN = 108
KEY_LEFTCTRL = 29
KEY_RIGHTCTRL = 97
KEY_LEFTSHIFT = 42
KEY_RIGHTSHIFT = 54
KEY_LEFTALT = 56
KEY_RIGHTALT = 100
KEY_M = 50
KEY_V = 47
KEY_X = 45

MOD_KEYCODES: dict[str, int] = {
    "ctrl": KEY_RIGHTCTRL,
    "shift": KEY_RIGHTSHIFT,
    "alt": KEY_RIGHTALT,
}

KEY_BY_NAME: dict[str, int] = {
    "escape": KEY_ESC,
    "esc": KEY_ESC,
    "tab": KEY_TAB,
    "enter": KEY_ENTER,
    "backspace": KEY_BACKSPACE,
    "space": KEY_SPACE,
    "left": KEY_LEFT,
    "right": KEY_RIGHT,
    "up": KEY_UP,
    "down": KEY_DOWN,
}

# a–z keycodes (KEY_A = 30 … KEY_Z = 44)
for _i, _ch in enumerate("abcdefghijklmnopqrstuvwxyz"):
    KEY_BY_NAME[_ch] = 30 + _i


def session_env() -> dict[str, str]:
    env = os.environ.copy()
    uid = os.getuid()
    runtime = env.get("XDG_RUNTIME_DIR") or f"/run/user/{uid}"
    env.setdefault("XDG_RUNTIME_DIR", runtime)
    env.setdefault("WAYLAND_DISPLAY", "wayland-0")
    bus = Path(runtime) / "bus"
    if bus.exists():
        env.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path={bus}")
    env.setdefault("YDOTOOL_SOCKET", DEFAULT_YDOTOOL_SOCKET)
    return env


def _ydotool_key(*key_parts: str) -> bool:
    if not shutil.which("ydotool"):
        return False
    proc = subprocess.run(
        ["ydotool", "key", "-d", str(KEY_DELAY_MS), *key_parts],
        env=session_env(),
        capture_output=True,
        text=True,
    )
    return proc.returncode == 0


def _key_events(*events: tuple[int, int]) -> None:
    parts = [f"{code}:{pressed}" for code, pressed in events]
    _ydotool_key(*parts)


def _key_tap(keycode: int) -> None:
    _key_events((keycode, 1), (keycode, 0))


def _key_combo(mod: str, keycode: int) -> None:
    mod_code = MOD_KEYCODES.get(mod)
    if mod_code is None:
        _key_tap(keycode)
        return
    _key_events(
        (mod_code, 1),
        (keycode, 1),
        (keycode, 0),
        (mod_code, 0),
    )
    # Best-effort safety release in case an event gets dropped and a modifier
    # remains logically pressed, which can break later espanso trigger capture.
    _key_events(
        (KEY_LEFTCTRL, 0),
        (KEY_RIGHTCTRL, 0),
        (KEY_LEFTSHIFT, 0),
        (KEY_RIGHTSHIFT, 0),
        (KEY_LEFTALT, 0),
        (KEY_RIGHTALT, 0),
    )


def _run_pre_action(action: str) -> None:
    if action.startswith("combo:"):
        parts = action.split(":")
        if len(parts) == 3:
            _, mod, key_name = parts
            code = KEY_BY_NAME.get(key_name)
            if code is not None:
                _key_combo(mod, code)


def _run_named_keys(names: list[str]) -> None:
    for name in names:
        if name.startswith("combo:"):
            _run_pre_action(name)
            continue
        code = KEY_BY_NAME.get(name)
        if code is not None:
            _key_tap(code)


def _wl_copy(text: str) -> bool:
    if not shutil.which("wl-copy"):
        return False
    proc = subprocess.run(
        ["wl-copy"],
        input=text,
        env=session_env(),
        capture_output=True,
        text=True,
    )
    return proc.returncode == 0


def _lyx_command_sequence(cmd: str) -> None:
    """Remap.ahk sendLyXCommandSequence: Alt+X, paste command, Enter."""
    time.sleep(LYX_CMD_DELAY_S)
    _key_combo("alt", KEY_X)
    time.sleep(LYX_CMD_DELAY_S)
    if _wl_copy(cmd):
        time.sleep(0.05)
        _key_tap(KEY_ENTER)
    else:
        _debug("wl-copy missing; cannot send lyx_cmd")


def _debug(msg: str) -> None:
    if os.environ.get("ESPANSO_LYX_DEBUG", "").strip() not in ("1", "true", "yes"):
        return
    try:
        with DEBUG_LOG.open("a", encoding="utf-8") as fh:
            fh.write(msg.rstrip() + "\n")
    except OSError:
        pass


def _read_stack(path: Path) -> list[list[str]]:
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []


def _write_stack(path: Path, stack: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(stack), encoding="utf-8")


def _queue_deferred(spec: dict, stack_file: Path) -> None:
    deferred = spec.get("deferred") or []
    if not deferred:
        return
    stack = _read_stack(stack_file)
    stack.extend(deferred)
    _write_stack(stack_file, stack)
    _debug(f"queue {deferred!r} -> {stack_file} now {stack!r}")


def _spawn_delayed_keys(hotstring: str) -> None:
    spec = HOTSTRINGS.get(hotstring)
    if not spec or not spec.get("immediate"):
        return
    subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), "keys", hotstring],
        env=session_env(),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def apply_hotstring(hotstring: str, stack_file: Path) -> str:
    spec = HOTSTRINGS.get(hotstring)
    if spec is None:
        return ""

    for pre in spec.get("pre") or []:
        _run_pre_action(pre)

    lyx_cmd = spec.get("lyx_cmd")
    if lyx_cmd:
        _lyx_command_sequence(lyx_cmd)

    _queue_deferred(spec, stack_file)
    _spawn_delayed_keys(hotstring)
    return spec.get("replace") or ""


def run_immediate_keys(hotstring: str) -> None:
    spec = HOTSTRINGS.get(hotstring)
    if not spec:
        return
    time.sleep(PASTE_DELAY_S)
    _run_named_keys(spec.get("immediate") or [])


def pop_action(stack_file: Path) -> None:
    time.sleep(POP_DELAY_S)
    stack = _read_stack(stack_file)
    if not stack:
        _debug(f"pop {stack_file}: stack empty")
        return
    action = stack.pop(0)
    _write_stack(stack_file, stack)
    _debug(f"pop {stack_file}: run {action!r}, left {stack!r}")
    _run_named_keys(action)


def schedule_pop(stack_file: Path) -> None:
    subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), "pop", str(stack_file)],
        env=session_env(),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def main() -> int:
    if len(sys.argv) < 2:
        return 2

    mode = sys.argv[1]

    if mode == "apply":
        if len(sys.argv) < 4:
            return 2
        print(apply_hotstring(sys.argv[2], Path(sys.argv[3]).expanduser()))
        return 0

    if mode == "keys":
        if len(sys.argv) < 3:
            return 2
        run_immediate_keys(sys.argv[2])
        return 0

    if mode == "pop":
        if len(sys.argv) < 3:
            return 2
        pop_action(Path(sys.argv[2]).expanduser())
        print("")
        return 0

    if mode == "schedule-pop":
        if len(sys.argv) < 3:
            return 2
        schedule_pop(Path(sys.argv[2]).expanduser())
        print("")
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
