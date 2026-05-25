"""
Inject keyboard actions into the focused app via ydotool (Wayland).

ydotool 1.x 'key' expects numeric keycodes (linux/input-event-codes.h).
Uses Right Ctrl (not Left) so swapped Caps Lock / Ctrl keyboards still work.
Hotstring text is placed on the clipboard (wl-copy) and pasted with Right Ctrl+V.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

DEFAULT_YDOTOOL_SOCKET = "/tmp/.ydotool_socket"

# linux/input-event-codes.h
KEY_BACKSPACE = 14
KEY_LEFT = 105
KEY_RIGHTCTRL = 97
KEY_V = 47
KEY_M = 50
KEY_SPACE = 57

KEY_DELAY_MS = 3
WL_COPY_TIMEOUT_S = 1.5

# Preloaded at startup so hotstring fire only pastes (no wl-copy wait on Space-up).
_CLIPBOARD_READY: set[str] = set()


def session_env() -> dict[str, str]:
    env = os.environ.copy()
    uid = os.getuid()
    runtime = env.get("XDG_RUNTIME_DIR") or f"/run/user/{uid}"
    env.setdefault("XDG_RUNTIME_DIR", runtime)
    env.setdefault("WAYLAND_DISPLAY", "wayland-0")
    bus = Path(runtime) / "bus"
    if bus.exists():
        env.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path={bus}")
    return env


def ydotool_env() -> dict[str, str]:
    env = session_env()
    env.setdefault("YDOTOOL_SOCKET", DEFAULT_YDOTOOL_SOCKET)
    return env


def _run(cmd: list[str], *, input_text: str | None = None, env: dict[str, str] | None = None) -> None:
    run_env = session_env() if env is None else env
    timeout = WL_COPY_TIMEOUT_S if cmd and any("wl-copy" in part for part in cmd) else 5
    try:
        result = subprocess.run(
            cmd,
            input=input_text,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=run_env,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(f"command not found: {cmd[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"timeout ({timeout}s): {' '.join(cmd)}") from exc
    if result.returncode != 0:
        err = (result.stderr or result.stdout or "").strip()
        raise RuntimeError(f"{' '.join(cmd)} failed ({result.returncode}): {err}")


def ydotool_available() -> bool:
    return shutil.which("ydotool") is not None


def ydotool_socket_hint() -> str:
    sock = os.environ.get("YDOTOOL_SOCKET", DEFAULT_YDOTOOL_SOCKET)
    return (
        f"ydotool socket: {sock}\n"
        "  ./scripts/start_ydotoold.sh\n"
        "  (Do not use sudo ydotoold — socket stays root-owned.)"
    )


def set_clipboard(text: str) -> None:
    wl = shutil.which("wl-copy")
    if wl:
        _run([wl, "-n"], input_text=text, env=session_env())
        _CLIPBOARD_READY.add(text)
        return
    xclip = shutil.which("xclip")
    if xclip:
        _run([xclip, "-selection", "clipboard"], input_text=text, env=session_env())
        _CLIPBOARD_READY.add(text)
        return
    raise RuntimeError("clipboard failed: install wl-clipboard (wl-copy) or xclip")


def preload_clipboards(texts: list[str]) -> None:
    """Load hotstring clipboard payloads once at startup (avoids wl-copy on Space-up)."""
    for text in texts:
        if text not in _CLIPBOARD_READY:
            set_clipboard(text)


def ensure_clipboard(text: str) -> None:
    if text not in _CLIPBOARD_READY:
        set_clipboard(text)


def _ydotool(cmd: list[str]) -> None:
    if not ydotool_available():
        raise RuntimeError("ydotool not found (install ydotool; ./scripts/start_ydotoold.sh)")
    _run(["ydotool", *cmd], env=ydotool_env())


def _ydotool_key(*key_parts: str) -> None:
    _ydotool(["key", "-d", str(KEY_DELAY_MS), *key_parts])


def _key_events(*events: tuple[int, int]) -> None:
    parts = [f"{code}:{pressed}" for code, pressed in events]
    _ydotool_key(*parts)


def key_tap(keycode: int) -> None:
    _key_events((keycode, 1), (keycode, 0))


def key_combo_right_ctrl(keycode: int) -> None:
    _key_events(
        (KEY_RIGHTCTRL, 1),
        (keycode, 1),
        (keycode, 0),
        (KEY_RIGHTCTRL, 0),
    )


def type_char(ch: str) -> None:
    """Forward one character to the focused app while the physical keyboard is grabbed."""
    _ydotool(["type", "-d", "1", ch])


def paste_clipboard() -> None:
    key_combo_right_ctrl(KEY_V)


def backspace(count: int = 1) -> None:
    if count <= 0:
        return
    parts: list[str] = []
    for _ in range(count):
        parts.extend([f"{KEY_BACKSPACE}:1", f"{KEY_BACKSPACE}:0"])
    _ydotool_key(*parts)


def tap_space() -> None:
    key_tap(KEY_SPACE)


def hotstring_e() -> None:
    """Remap.ahk Hotstring_e0: ^m, paste \\ensuremath{}, cursor left."""
    key_combo_right_ctrl(KEY_M)
    ensure_clipboard(r"\ensuremath{}")
    paste_clipboard()
    key_tap(KEY_LEFT)


def hotstring_eq() -> None:
    """Remap.ahk eq0: paste \\equiv."""
    ensure_clipboard(r"\equiv")
    paste_clipboard()
