#!/usr/bin/env python3
"""LyX espanso hotstring helper — all actions via ~/.lyx/lyxpipe.in command-sequence.

Modes:
  apply <hotstring> <stack_file>
  inject <hotstring>   # delayed lyxpipe worker (after espanso backspace)
  pop <stack_file>
  schedule-pop <stack_file>
  clear <stack_file>   # empty deferred stack (same as j;clrJ)
  lyxpipe <sequence-body>   # debug: send one command-sequence immediately
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))
from espanso_lyx_hotstrings_data import HOTSTRINGS

DEFAULT_LYXPIPE_IN = Path.home() / ".lyx" / "lyxpipe.in"
# Espanso deletes the trigger after `apply` returns; the spawned inject worker
# needs a short yield before lyxpipe. Override: ESPANSO_LYX_TRIGGER_DELAY.
TRIGGER_READY_DELAY_S = float(os.environ.get("ESPANSO_LYX_TRIGGER_DELAY", "0.08"))
DEBUG_LOG = Path("/tmp/espanso_lyx_debug.log")
DEFAULT_COMMAND_LOG = Path("/tmp/espanso_lyx_commands.log")
_HANDLER = Path(__file__).resolve()


def _lyxpipe_path() -> Path:
    return Path(os.environ.get("LYXPIPE_IN", str(DEFAULT_LYXPIPE_IN))).expanduser()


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


def _command_log_path() -> Path | None:
    raw = os.environ.get("ESPANSO_LYX_COMMAND_LOG", str(DEFAULT_COMMAND_LOG)).strip()
    if raw.lower() in ("", "0", "false", "no", "off"):
        return None
    return Path(raw).expanduser()


def _log_command(line: str, *, pipe: Path, context: str = "") -> None:
    log_path = _command_log_path()
    if log_path is None:
        return
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    prefix = f"[{context}] " if context else ""
    try:
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(f"{stamp}  {prefix}{line}  -> {pipe}\n")
    except OSError as exc:
        _debug(f"command log write failed ({log_path}): {exc}")


def _lyxpipe_script() -> Path:
    override = os.environ.get("ESPANSO_LYX_LYXPIPE_SCRIPT", "").strip()
    if override:
        return Path(override).expanduser()
    return _SCRIPT_DIR / "espanso_lyx_lyxpipe.sh"


def _wait_for_espanso_backspace() -> None:
    if TRIGGER_READY_DELAY_S > 0:
        time.sleep(TRIGGER_READY_DELAY_S)


def _spawn_delayed_inject(hotstring: str) -> None:
    """Mirror old _spawn_delayed_keys: return from apply, then inject in a worker."""
    spec = HOTSTRINGS.get(hotstring)
    if not spec:
        return
    if not (spec.get("lyx_sequence") or "").strip():
        return
    popen_kwargs: dict = {"start_new_session": True}
    if _debug_enabled():
        popen_kwargs["stderr"] = None
        popen_kwargs["stdout"] = None
    else:
        popen_kwargs["stdout"] = subprocess.DEVNULL
        popen_kwargs["stderr"] = subprocess.DEVNULL
    subprocess.Popen(
        [sys.executable, str(_HANDLER), "inject", hotstring],
        **popen_kwargs,
    )


def run_delayed_inject(hotstring: str) -> bool:
    """Mirror old run_immediate_keys: sleep first, then send lyxpipe."""
    spec = HOTSTRINGS.get(hotstring)
    if not spec:
        return False
    _wait_for_espanso_backspace()
    sequence = spec.get("lyx_sequence") or ""
    if not sequence:
        return False
    return _send_lyxpipe(sequence, context=f"apply {hotstring}")


def _send_lyxpipe(sequence_body: str, *, context: str = "") -> bool:
    """Send LYXCMD:bash:command-sequence:<body> via espanso_lyx_lyxpipe.sh."""
    body = sequence_body.strip()
    if not body:
        return False
    if not body.endswith(";"):
        body = f"{body};"
    line = f"LYXCMD:bash:command-sequence:{body}"
    pipe = _lyxpipe_path()
    script = _lyxpipe_script()
    _log_command(line, pipe=pipe, context=context)
    _debug(f"lyxpipe -> {pipe} via {script}: {line!r}")
    if not script.is_file():
        _debug(f"lyxpipe script missing: {script}")
        return False
    env = os.environ.copy()
    env["LYXPIPE_IN"] = str(pipe)
    try:
        result = subprocess.run(
            [str(script), line],
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        _debug(f"lyxpipe script failed: {exc}")
        return False
    if result.returncode != 0:
        err = (result.stderr or result.stdout or "").strip()
        _debug(f"lyxpipe script exit {result.returncode}: {err}")
        return False
    return True


def _read_stack(path: Path) -> list[str]:
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    if not isinstance(raw, list):
        return []
    out: list[str] = []
    for item in raw:
        if isinstance(item, str):
            out.append(item)
        elif isinstance(item, list):
            # Legacy stack entries (action name lists) — skip silently.
            _debug(f"legacy stack entry ignored: {item!r}")
    return out


def _write_stack(path: Path, stack: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(stack), encoding="utf-8")


def _queue_deferred(spec: dict, stack_file: Path) -> None:
    deferred = spec.get("lyx_deferred") or []
    if not deferred:
        return
    stack = _read_stack(stack_file)
    # Match Remap.ahk moveCommands: last deferred group is pushed first, first
    # group last, so e.g. [['tab'], ['right']] -> [..., char-forward, cell-forward].
    for item in reversed(deferred):
        stack.append(item)
    _write_stack(stack_file, stack)
    _debug(f"queue lyx_deferred {deferred!r} -> {stack_file} now {stack!r}")


def _clear_stack(stack_file: Path) -> None:
    _write_stack(stack_file, [])
    _debug(f"clear stack -> {stack_file}")


def apply_hotstring(hotstring: str, stack_file: Path) -> str:
    spec = HOTSTRINGS.get(hotstring)
    if spec is None:
        return ""

    if spec.get("action") == "clear_stack":
        _clear_stack(stack_file)
        return ""

    _queue_deferred(spec, stack_file)
    _spawn_delayed_inject(hotstring)

    # Return "" so espanso only deletes the trigger; the inject worker sends
    # lyxpipe after TRIGGER_READY_DELAY_S (same pattern as old keys worker).
    return ""


def pop_action(stack_file: Path) -> None:
    _wait_for_espanso_backspace()
    stack = _read_stack(stack_file)
    if not stack:
        _debug(f"pop {stack_file}: stack empty")
        return
    sequence = stack.pop()
    _write_stack(stack_file, stack)
    _debug(f"pop {stack_file}: run {sequence!r}, left {stack!r}")
    _send_lyxpipe(sequence, context="pop deferred")


def schedule_pop(stack_file: Path) -> None:
    subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), "pop", str(stack_file)],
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
        sys.stdout.write(apply_hotstring(sys.argv[2], Path(sys.argv[3]).expanduser()))
        sys.stdout.flush()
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

    if mode == "clear":
        if len(sys.argv) < 3:
            return 2
        _clear_stack(Path(sys.argv[2]).expanduser())
        print("")
        return 0

    if mode == "inject":
        if len(sys.argv) < 3:
            return 2
        return 0 if run_delayed_inject(sys.argv[2]) else 1

    if mode == "lyxpipe":
        if len(sys.argv) < 3:
            return 2
        ok = _send_lyxpipe(sys.argv[2], context="lyxpipe")
        print("ok" if ok else "failed", flush=True)
        return 0 if ok else 1

    return 2


if __name__ == "__main__":
    sys.exit(main())
