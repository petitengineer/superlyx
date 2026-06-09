#!/usr/bin/env python3
"""LyX espanso hotstring helper (paste + keyd/ydotool cursor keys / LyX commands).

Modes:
  apply <hotstring> <stack_file>
  keys <hotstring>
  pop <stack_file>
  schedule-pop <stack_file>
  paste-text <text>   # debug: set clipboard + paste (focus LyX first)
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
# Espanso deletes the trigger after `apply` returns; the spawned worker needs a
# short yield before pre-actions (e.g. Ctrl+M). Override: ESPANSO_LYX_TRIGGER_DELAY.
TRIGGER_READY_DELAY_S = float(os.environ.get("ESPANSO_LYX_TRIGGER_DELAY", "0.08"))
CLIPBOARD_READY_TIMEOUT_S = 2.0
CLIPBOARD_POLL_INTERVAL_S = 0.005
DEBUG_LOG = Path("/tmp/espanso_lyx_debug.log")
JEJ_REPLACE = r"\ensuremath{}"
# Hotstrings whose apply path returns "" (inject mode; keys worker).
SCRIPT_ONLY_HOTSTRINGS = frozenset({"e", "eb", "ee"})
JEJ_HOTSTRING = "e"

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
KEY_F24 = 194

MOD_KEYCODES: dict[str, int] = {
    "ctrl": KEY_RIGHTCTRL,
    "shift": KEY_RIGHTSHIFT,
    "alt": KEY_RIGHTALT,
}

KEYD_MOD_PREFIX: dict[str, str] = {
    "ctrl": "C",
    "alt": "A",
    "shift": "S",
    "meta": "M",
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
    "f24": KEY_F24,
}

# a–z keycodes from linux/input-event-codes.h. These are NOT sequential
# (KEY_A=30 but KEY_B=48, KEY_M=50, ...), so they must be listed explicitly.
_LETTER_KEYCODES: dict[str, int] = {
    "a": 30, "b": 48, "c": 46, "d": 32, "e": 18, "f": 33, "g": 34,
    "h": 35, "i": 23, "j": 36, "k": 37, "l": 38, "m": 50, "n": 49,
    "o": 24, "p": 25, "q": 16, "r": 19, "s": 31, "t": 20, "u": 22,
    "v": 47, "w": 17, "x": 45, "y": 21, "z": 44,
}
KEY_BY_NAME.update(_LETTER_KEYCODES)

KEYD_KEY_BY_NAME: dict[str, str] = {
    "escape": "esc",
    "esc": "esc",
    "enter": "enter",
    "backspace": "backspace",
    "space": "space",
    "left": "left",
    "right": "right",
    "up": "up",
    "down": "down",
    "tab": "tab",
}
KEYD_KEY_BY_NAME.update({name: name for name in _LETTER_KEYCODES})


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


def _keyd_do(macro: str) -> bool:
    """Inject a key/macro through keyd's virtual keyboard (same path as real keys)."""
    if not shutil.which("keyd"):
        return False
    proc = subprocess.run(
        ["keyd", "do", macro],
        env=session_env(),
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        _debug(f"keyd do {macro!r} failed: {proc.stderr.strip()}")
        return False
    return True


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


def _jej_script_path() -> Path | None:
    """Locate tested-script/ydotooltest.sh (repo or deployed next to this handler)."""
    candidates = [
        Path(__file__).resolve().parent / "ydotooltest.sh",
        Path(__file__).resolve().parent.parent / "tested-script" / "ydotooltest.sh",
    ]
    root = os.environ.get("LINUXSHORTCUTS_ROOT")
    if root:
        candidates.insert(0, Path(root) / "tested-script" / "ydotooltest.sh")
    for path in candidates:
        if path.is_file():
            return path
    return None


def _generalpaste_script_path() -> Path | None:
    """Locate tested-script/generalpaste.sh (repo or deployed next to this handler)."""
    candidates = [
        Path(__file__).resolve().parent / "generalpaste.sh",
        Path(__file__).resolve().parent.parent / "tested-script" / "generalpaste.sh",
    ]
    root = os.environ.get("LINUXSHORTCUTS_ROOT")
    if root:
        candidates.insert(0, Path(root) / "tested-script" / "generalpaste.sh")
    for path in candidates:
        if path.is_file():
            return path
    return None


def _action_to_generalpaste_token(action: str) -> str:
    """Map handler action names to generalpaste.sh tokens (e.g. combo:ctrl:m -> C-m)."""
    if action.startswith("combo:"):
        parts = action.split(":")
        if len(parts) == 3:
            _, mod, key_name = parts
            prefix = KEYD_MOD_PREFIX.get(mod, mod[:1].upper() if mod else "")
            return f"{prefix}-{key_name}" if prefix else key_name
    return action


def _generalpaste_args(hotstring: str, spec: dict) -> tuple[str, str, list[str]] | None:
    """Build (paste_text, precmd, actions) for generalpaste.sh, or None if not applicable."""
    pre = spec.get("pre") or []
    immediate = spec.get("immediate") or []
    if not pre and not immediate:
        return None

    precmd = _action_to_generalpaste_token(pre[0]) if pre else ""
    actions = [_action_to_generalpaste_token(p) for p in pre[1:]] + list(immediate)
    return (spec.get("replace") or "", precmd, actions)


def _run_bash_script(script: Path, label: str, *args: str) -> bool:
    cmd = ["bash", str(script), *args]
    _debug(f"{label} argv: {cmd!r}")
    run_kwargs: dict = {"env": session_env()}
    if _debug_enabled():
        run_kwargs["stderr"] = None
        run_kwargs["stdout"] = None
    else:
        run_kwargs["capture_output"] = True
        run_kwargs["text"] = True
    proc = subprocess.run(cmd, **run_kwargs)
    if proc.returncode != 0:
        err = proc.stderr.strip() if proc.stderr else ""
        _debug(f"{label}: {script} failed ({proc.returncode}): {err}")
        return False
    return True


def _run_jej_sequence() -> bool:
    """jej (hotstring `e`): run tested-script/ydotooltest.sh verbatim."""
    script = _jej_script_path()
    if script is None:
        _debug("jej: ydotooltest.sh not found")
        return False
    return _run_bash_script(script, "jej")


def _run_generalpaste(paste_text: str, precmd: str, *actions: str) -> bool:
    script = _generalpaste_script_path()
    if script is None:
        _debug("generalpaste.sh not found")
        return False
    return _run_bash_script(script, "generalpaste", paste_text, precmd, *actions)


def _run_hotstring_generalpaste(hotstring: str, spec: dict) -> bool:
    args = _generalpaste_args(hotstring, spec)
    if args is None:
        return False
    paste_text, precmd, actions = args
    return _run_generalpaste(paste_text, precmd, *actions)


def _key_events(*events: tuple[int, int]) -> bool:
    parts = [f"{code}:{pressed}" for code, pressed in events]
    return _ydotool_key(*parts)


def _key_tap(keycode: int) -> bool:
    return _key_events((keycode, 1), (keycode, 0))


def _key_combo(mod: str, keycode: int) -> bool:
    mod_code = MOD_KEYCODES.get(mod)
    if mod_code is None:
        return _key_tap(keycode)
    ok = _key_events(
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
    return ok


def _inject_combo(mod: str, key_name: str) -> bool:
    prefix = KEYD_MOD_PREFIX.get(mod)
    keyd_key = KEYD_KEY_BY_NAME.get(key_name, key_name)
    if prefix and _keyd_do(f"{prefix}-{keyd_key}"):
        return True
    code = KEY_BY_NAME.get(key_name)
    if code is not None:
        return _key_combo(mod, code)
    return False


def _inject_named_key(name: str) -> bool:
    if name.startswith("combo:"):
        parts = name.split(":")
        if len(parts) == 3:
            _, mod, key_name = parts
            return _inject_combo(mod, key_name)
        return False
    keyd_key = KEYD_KEY_BY_NAME.get(name)
    if keyd_key and _keyd_do(keyd_key):
        return True
    code = KEY_BY_NAME.get(name)
    if code is not None:
        return _key_tap(code)
    return False


def _run_pre_action(action: str) -> None:
    _inject_named_key(action)


def _run_named_keys(names: list[str]) -> None:
    for name in names:
        _inject_named_key(name)


def _clipboard_read() -> tuple[str | None, bool]:
    """Run wl-paste and return (text, success). Does not paste into any app."""
    if not shutil.which("wl-paste"):
        return None, False
    proc = subprocess.run(
        ["wl-paste", "-n"],
        env=session_env(),
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return None, False
    return proc.stdout, True


def _clipboard_ready(text: str) -> bool:
    """Poll wl-paste until the clipboard holds `text` (no fixed pre-paste delay)."""
    deadline = time.monotonic() + CLIPBOARD_READY_TIMEOUT_S
    while time.monotonic() < deadline:
        current, ok = _clipboard_read()
        if not ok:
            return False
        if current == text:
            return True
        time.sleep(CLIPBOARD_POLL_INTERVAL_S)
    _debug(f"paste: wl-paste never saw expected text {text!r}")
    return False


def _type_text(text: str) -> None:
    """Type text via ydotool when clipboard paste is unavailable."""
    if not text:
        return
    if not shutil.which("ydotool"):
        return
    subprocess.run(
        ["ydotool", "type", "--key-delay", str(KEY_DELAY_MS), "--file", "-"],
        input=text,
        env=session_env(),
        capture_output=True,
        text=True,
    )


def _paste_trigger() -> bool:
    """Send paste via keyd (preferred), else F24->C-v (keyd remap), else ydotool Ctrl+V."""
    if _keyd_do("C-v"):
        return True
    if _key_tap(KEY_F24):
        return True
    return _key_combo("ctrl", KEY_V)


def _paste_text(text: str) -> bool:
    """Paste: wl-copy (foreground, paste-once) -> verify -> keyd/ydotool paste -> wait.

    wl-copy --foreground --paste-once exits when LyX consumes the clipboard, so
    we avoid fixed sleeps between copy and the following cursor keys.
    """
    if not text:
        return False
    if not shutil.which("wl-copy") or not shutil.which("wl-paste"):
        _debug("paste: wl-clipboard tools missing")
        return False

    proc = subprocess.Popen(
        ["wl-copy", "-n", "--paste-once", "-f"],
        stdin=subprocess.PIPE,
        env=session_env(),
    )
    try:
        proc.stdin.write(text.encode())
        proc.stdin.close()
    except OSError:
        proc.kill()
        _debug("paste: wl-copy stdin failed")
        return False

    if not _clipboard_ready(text):
        proc.kill()
        proc.wait()
        return False
    if not _paste_trigger():
        _debug("paste: keyd/ydotool paste trigger failed")
        proc.kill()
        proc.wait()
        return False

    try:
        proc.wait(timeout=CLIPBOARD_READY_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        _debug("paste: wl-copy --paste-once timed out (paste not consumed?)")
        return False

    if proc.returncode != 0:
        _debug(f"paste: wl-copy exited {proc.returncode}")
        return False
    return True


def _lyx_command_sequence(cmd: str) -> None:
    """Remap.ahk sendLyXCommandSequence: Alt+X, paste command, Enter."""
    if not _inject_combo("alt", "x"):
        _debug("lyx_cmd: Alt+X failed")
        return
    if _paste_text(cmd):
        _inject_named_key("enter")
    else:
        _debug("paste failed; cannot send lyx_cmd")


def _debug_enabled() -> bool:
    return os.environ.get("ESPANSO_LYX_DEBUG", "").strip().lower() in (
        "1",
        "true",
        "yes",
    )


def _debug(msg: str) -> None:
    if not _debug_enabled():
        return
    print(msg, file=sys.stderr, flush=True)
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
    if not spec:
        return
    if hotstring != JEJ_HOTSTRING and not (spec.get("immediate") or spec.get("pre")):
        return
    popen_kwargs: dict = {
        "env": session_env(),
        "start_new_session": True,
    }
    if _debug_enabled():
        popen_kwargs["stderr"] = None
        popen_kwargs["stdout"] = None
    else:
        popen_kwargs["stdout"] = subprocess.DEVNULL
        popen_kwargs["stderr"] = subprocess.DEVNULL
    subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), "keys", hotstring],
        **popen_kwargs,
    )


def apply_hotstring(hotstring: str, stack_file: Path) -> str:
    spec = HOTSTRINGS.get(hotstring)
    if spec is None:
        return ""

    lyx_cmd = spec.get("lyx_cmd")
    if lyx_cmd:
        _lyx_command_sequence(lyx_cmd)

    _queue_deferred(spec, stack_file)
    _spawn_delayed_keys(hotstring)

    # Pre/script-only/immediate hotstrings must return "" so espanso only deletes
    # the trigger. The keys worker pastes replace then runs cursor keys; with
    # backend: clipboard, a non-empty stdout or empty replace can paste stale
    # clipboard content instead.
    if spec.get("pre") or hotstring in SCRIPT_ONLY_HOTSTRINGS or spec.get("immediate"):
        return ""
    return spec.get("replace") or ""


def run_immediate_keys(hotstring: str) -> None:
    spec = HOTSTRINGS.get(hotstring)
    if not spec:
        return
    if TRIGGER_READY_DELAY_S > 0:
        time.sleep(TRIGGER_READY_DELAY_S)

    if hotstring == JEJ_HOTSTRING:
        if not _run_jej_sequence():
            _debug("jej: ydotooltest.sh failed")
        return

    if _run_hotstring_generalpaste(hotstring, spec):
        return

    if spec.get("pre"):
        for pre in spec.get("pre") or []:
            _run_pre_action(pre)

    replacement = spec.get("replace") or ""
    if replacement and (spec.get("pre") or spec.get("immediate")):
        if not _paste_text(replacement):
            _debug(f"paste failed for {hotstring!r}; falling back to ydotool type")
            _type_text(replacement)

    _run_named_keys(spec.get("immediate") or [])


def pop_action(stack_file: Path) -> None:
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
        # No trailing newline: espanso uses stdout verbatim as the replacement.
        sys.stdout.write(apply_hotstring(sys.argv[2], Path(sys.argv[3]).expanduser()))
        sys.stdout.flush()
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

    if mode == "paste-text":
        if len(sys.argv) < 3:
            return 2
        if sys.argv[2] == JEJ_REPLACE:
            ok = _run_jej_sequence()
        else:
            ok = _paste_text(sys.argv[2])
        print("ok" if ok else "failed", flush=True)
        return 0 if ok else 1

    return 2


if __name__ == "__main__":
    sys.exit(main())
