#!/usr/bin/env python3
"""
Probe whether LyX is the focused window on Fedora GNOME + Wayland.

Your LyX (Flatpak org.lyx.LyX, Qt on Wayland) is NOT visible to xdotool when focused.
GNOME Shell Eval often returns (false, '') — blocked on recent GNOME — so AT-SPI is the
primary method here.

Testing without keeping the terminal focused:
  python3 check_lyx_focus.py --watch --log /tmp/lyx-focus.log --notify &
  # switch between LyX and other apps, then:
  cat /tmp/lyx-focus.log

Enable accessibility once (required for AT-SPI):
  gsettings set org.gnome.desktop.interface toolkit-accessibility true
  sudo dnf install python3-pyatspi at-spi2-core
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from lyx_focus import diagnose_atspi, is_lyx_application, probe_atspi, probe_focus, probe_xdotool

QT_LYX_CLASS_RE = re.compile(r"^Qt\d{1,4}QWindowIcon$", re.IGNORECASE)
DEFAULT_LOG = Path("/tmp/lyx-focus-watch.log")


def session_info() -> dict[str, str]:
    return {
        "XDG_SESSION_TYPE": os.environ.get("XDG_SESSION_TYPE", "(unset)"),
        "WAYLAND_DISPLAY": os.environ.get("WAYLAND_DISPLAY", "(unset)"),
        "DISPLAY": os.environ.get("DISPLAY", "(unset)"),
    }


def run(cmd: list[str], timeout: float = 2.0) -> tuple[int, str, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        out = (p.stdout or "").strip()
        err = (p.stderr or "").strip()
        return p.returncode, out if out else err, err
    except FileNotFoundError:
        return 127, "", f"command not found: {cmd[0]}"
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"


def _parse_gnome_eval_response(out: str) -> tuple[bool, str]:
    """
    gdbus returns e.g. (true, '["LyX","LyX"]') or (false, '').
    First boolean is whether Shell accepted/ran the JS — NOT whether LyX is focused.
    """
    m = re.match(r"\(\s*(true|false)\s*,\s*'(.*)'\s*\)", out, re.DOTALL | re.IGNORECASE)
    if not m:
        return False, out
    accepted = m.group(1).lower() == "true"
    payload = m.group(2)
    return accepted, payload


def method_atspi() -> dict:
    return probe_atspi()


def method_gnome_shell_eval(js: str, label: str) -> dict:
    rc, out, err = run(
        [
            "gdbus",
            "call",
            "--session",
            "--dest",
            "org.gnome.Shell",
            "--object-path",
            "/org/gnome/Shell",
            "--method",
            "org.gnome.Shell.Eval",
            js,
        ],
        timeout=3.0,
    )
    if rc != 0:
        return {"ok": False, "method": label, "detail": err or out}

    accepted, payload = _parse_gnome_eval_response(out)
    if not accepted:
        return {
            "ok": False,
            "method": label,
            "detail": (
                "org.gnome.Shell.Eval blocked (returns false) — common on GNOME 45+. "
                "Use AT-SPI instead."
            ),
            "raw": out,
        }

    is_lyx = is_lyx_application(payload) or "lyx" in payload.lower()
    qt_match = bool(QT_LYX_CLASS_RE.search(payload))

    return {
        "ok": True,
        "method": label,
        "raw": payload,
        "is_lyx": is_lyx,
        "qt_class_match": qt_match,
        "signature": payload,
    }


def method_xdotool_safe() -> dict:
    rc, win_id, err = run(["xdotool", "getactivewindow"])
    if rc != 0 or not win_id:
        return {
            "ok": False,
            "method": "xdotool+xprop",
            "detail": err or "no X11 active window",
        }

    if not re.fullmatch(r"0x[0-9a-fA-F]+", win_id):
        return {
            "ok": False,
            "method": "xdotool+xprop",
            "detail": f"unexpected window id {win_id!r}",
        }

    rc2, xprop_out, xerr = run(["xprop", "-id", win_id, "WM_CLASS", "WM_NAME"])
    if rc2 != 0:
        return {
            "ok": False,
            "method": "xdotool+xprop",
            "detail": xerr or xprop_out or "xprop failed",
        }

    wm_class = wm_name = ""
    for line in xprop_out.splitlines():
        if line.startswith("WM_CLASS"):
            wm_class = line
        elif line.startswith("WM_NAME"):
            wm_name = line

    is_lyx = is_lyx_application(wm_class, wm_name) or "lyx" in (wm_class + wm_name).lower()
    return {
        "ok": True,
        "method": "xdotool+xprop",
        "window_id": win_id,
        "wm_class": wm_class,
        "wm_name": wm_name,
        "is_lyx": is_lyx,
        "signature": f"{wm_class}|{wm_name}",
        "note": "Only sees XWayland focus, not native Wayland LyX",
    }


GNOME_EVAL_SNIPPETS = [
    (
        "gnome_shell_wm_class",
        "global.display.focus_window ? "
        "JSON.stringify(global.display.focus_window.get_wm_class()) : 'null'",
    ),
    (
        "gnome_shell_title",
        "global.display.focus_window ? "
        "global.display.focus_window.get_title() : 'null'",
    ),
]


def collect_methods(use_xdotool: bool, use_gnome: bool) -> list[dict]:
    methods: list[dict] = [probe_focus()]
    if use_xdotool:
        methods.append(probe_xdotool())  # raw X11 probe (compare with hybrid)
    methods.append(probe_atspi())  # Wayland-native path (compare)
    if use_gnome:
        for label, js in GNOME_EVAL_SNIPPETS:
            methods.append(method_gnome_shell_eval(js, label))
    if use_xdotool:
        methods.append(method_xdotool_safe())
    return methods


def summarize(methods: list[dict]) -> bool:
    return any(m.get("ok") and m.get("is_lyx") for m in methods)


def focus_signature(methods: list[dict]) -> str:
    """Changes when any working probe sees a different focused target."""
    parts: list[str] = []
    for m in methods:
        if not m.get("ok"):
            continue
        sig = m.get("signature")
        if sig:
            parts.append(f"{m['method']}:{sig}")
        elif m.get("raw"):
            parts.append(f"{m['method']}:{m['raw']}")
        elif m.get("app_name"):
            parts.append(f"{m['method']}:{m.get('app_name')}|{m.get('is_lyx')}")
    return " || ".join(parts) if parts else "(no working probe)"


def format_report(methods: list[dict], session: dict[str, str]) -> str:
    lines: list[str] = []
    lines.append("=== Session ===")
    for k, v in session.items():
        lines.append(f"  {k}: {v}")

    lines.append("")
    lines.append("=== Focus probes ===")
    for m in methods:
        label = m.get("method", "?")
        if not m.get("ok"):
            lines.append(f"  [{label}] FAILED: {m.get('detail', 'unknown')}")
            continue
        parts = [f"[{label}]"]
        for key in (
            "app_name",
            "app_id",
            "app_active",
            "role",
            "focused_name",
            "wm_class",
            "wm_name",
            "window_id",
            "raw",
            "note",
        ):
            if key in m and m[key]:
                parts.append(f"{key}={m[key]!r}")
        if "qt_class_match" in m:
            parts.append(f"qt_class_match={m['qt_class_match']}")
        for key in (
            "wm_class",
            "wm_quality",
            "window_id",
            "lyx_live_focus",
            "windowname",
            "cmdline",
            "atspi_reason",
            "xdotool_wm_class",
            "detail",
        ):
            if key in m and m[key]:
                parts.append(f"{key}={m[key]!r}")
        parts.append(f"is_lyx={m.get('is_lyx', False)}")
        lines.append("  " + " ".join(parts))

    focused = summarize(methods)
    sig = focus_signature(methods)
    working = [m["method"] for m in methods if m.get("ok")]
    lines.append("")
    lines.append("=== Verdict ===")
    lines.append(f"  LyX appears focused: {focused}")
    lines.append(f"  Focus signature: {sig}")
    if working:
        lines.append(f"  Working methods: {', '.join(working)}")
    else:
        lines.append("  No method succeeded — enable accessibility + install pyatspi.")
    return "\n".join(lines)


def notify_verdict(focused: bool, methods: list[dict]) -> None:
    title = "LyX focus test"
    body = "LyX focused" if focused else "LyX not focused"
    for m in methods:
        if m.get("ok") and m.get("method") == "atspi":
            body += f"\n{m.get('app_name', '?')} / {m.get('focused_name', '')[:40]}"
            break
    subprocess.run(["notify-send", title, body], check=False)


def append_log(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(text)
        if not text.endswith("\n"):
            f.write("\n")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Test LyX focus detection (AT-SPI for Flatpak Wayland LyX)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Setup (once):
  gsettings set org.gnome.desktop.interface toolkit-accessibility true
  sudo dnf install python3-pyatspi at-spi2-core libnotify

Watch while using LyX:
  python3 check_lyx_focus.py --watch --log /tmp/lyx-focus.log --notify &
""",
    )
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--interval", type=float, default=0.5)
    parser.add_argument("--log", type=Path, default=None)
    parser.add_argument("--notify", action="store_true")
    parser.add_argument(
        "--xdotool",
        action="store_true",
        help="Also try xdotool+xprop (XWayland only)",
    )
    parser.add_argument(
        "--gnome-eval",
        action="store_true",
        help="Also try org.gnome.Shell.Eval (usually blocked; for comparison)",
    )
    parser.add_argument(
        "--diagnose",
        action="store_true",
        help="Print all AT-SPI apps and exit (debug)",
    )
    args = parser.parse_args()

    if args.diagnose:
        print(diagnose_atspi())
        return 0

    log_path = args.log
    if args.watch and log_path is None:
        log_path = DEFAULT_LOG

    last_verdict: bool | None = None
    last_signature: str | None = None

    if args.watch:
        print(
            f"Watching every {args.interval}s"
            + (f" — log {log_path}" if log_path else "")
            + (" — notify on LyX verdict change" if args.notify else "")
            + "\nLogs when focus signature changes (any app → LyX → other).\n"
        )

    while True:
        session = session_info()
        methods = collect_methods(
            use_xdotool=args.xdotool,
            use_gnome=args.gnome_eval,
        )
        verdict = summarize(methods)
        sig = focus_signature(methods)
        report = format_report(methods, session)

        if args.watch:
            changed = sig != last_signature or verdict != last_verdict
            if changed:
                stamp = time.strftime("%Y-%m-%d %H:%M:%S")
                block = f"\n--- {stamp} ---\n{report}\n"
                print(block)
                if log_path:
                    append_log(log_path, block)
                if args.notify and verdict != last_verdict:
                    notify_verdict(verdict, methods)
                last_signature = sig
                last_verdict = verdict
            time.sleep(args.interval)
            continue

        print(report)
        if log_path:
            append_log(log_path, report)
        break

    return 0


if __name__ == "__main__":
    sys.exit(main())
