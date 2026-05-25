"""
Shared LyX focus detection for superlyx scripts.

Strategy (hybrid):
1. xdotool + WM_CLASS when an XWayland window has X11 focus (Brave, Cursor, Terminal…).
2. AT-SPI only when xdotool has no active X window (native Wayland LyX).

LyX must not use app-level STATE_ACTIVE alone — LyX often stays "active" in AT-SPI
while you work in another app.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

QT_LYX_CLASS_RE = re.compile(r"^Qt\d{1,4}QWindowIcon$", re.IGNORECASE)

LYX_ATSPI_NAMES = frozenset({"lyx"})
LYX_IGNORE_NAMES = frozenset({"_lyx", "lyx.exe"})
LYX_APP_ID_PREFIXES = ("org.lyx.lyx",)

LYX_FOCUS_ROLES = frozenset({
    "application",
    "frame",
    "window",
    "dialog",
    "document text",
    "document frame",
    "document-frame",
    "filling",
    "page tab",
    "panel",
    "text",
    "section",
    "paragraph",
    "edit",
})

STALE_LYX_ROLES = frozenset({"list item", "list", "menu item", "cell", "combo box", "menu"})

# FOCUSED on these counts as LyX input (Qt rarely sets STATE_ACTIVE on Wayland).
LYX_TYPED_FOCUS_ROLES = frozenset({
    "document text",
    "text",
    "paragraph",
    "document frame",
    "document-frame",
    "edit",
    "section",
})

SHELL_APP_NAMES = frozenset({"gnome-shell", "mutter", "plasma"})

# AT-SPI names that mean "user is not in LyX" if they have any keyboard focus.
OTHER_APP_NAMES = frozenset({
    "brave browser",
    "brave",
    "chromium",
    "chromium-browser",
    "google-chrome",
    "chrome",
    "firefox",
    "cursor",
    "code",
    "code - insiders",
    "org.gnome.terminal",
    "gnome-terminal",
    "konsole",
    "alacritty",
    "kitty",
    "wezterm",
    "foot",
    "microsoft edge",
    "vivaldi",
    "opera",
})

# Matched in WM_CLASS, window title, or /proc/pid/cmdline (lowercase).
FOREGROUND_NOT_LYX = (
    "brave",
    "chrome",
    "chromium",
    "firefox",
    "cursor",
    "code",
    "terminal",
    "gnome-terminal",
    "konsole",
    "alacritty",
    "kitty",
    "vivaldi",
    "opera",
    "edge",
    "microsoft-edge",
    "org.gnome.terminal",
    "wezterm",
    "foot",
)

WM_CLASS_NOT_LYX = FOREGROUND_NOT_LYX


def is_lyx_application(app_name: str, app_id: str = "") -> bool:
    name = (app_name or "").strip()
    lower = name.lower()
    if lower in LYX_IGNORE_NAMES:
        return False
    if lower in LYX_ATSPI_NAMES:
        return True
    aid = (app_id or "").strip().lower()
    if not aid:
        return False
    return any(aid == prefix or aid.startswith(prefix + ".") for prefix in LYX_APP_ID_PREFIXES)


def _wm_class_indicates_lyx(wm_class: str) -> bool:
    blob = wm_class.lower()
    if "lyx" in blob.split():
        return True
    if QT_LYX_CLASS_RE.search(wm_class):
        return True
    return False


def _wm_class_indicates_other_app(wm_class: str) -> bool:
    blob = wm_class.lower()
    return any(token in blob for token in WM_CLASS_NOT_LYX)


def _run_xdotool(args: list[str], timeout: float = 1.5) -> tuple[int, str, str]:
    try:
        p = subprocess.run(
            ["xdotool", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        out = (p.stdout or "").strip()
        err = (p.stderr or "").strip()
        return p.returncode, out if out else err, err
    except FileNotFoundError:
        return 127, "", "xdotool not installed"
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"


def _read_proc_cmdline(pid: str) -> str:
    try:
        raw = Path(f"/proc/{pid}/cmdline").read_bytes()
        return raw.replace(b"\x00", b" ").decode("utf-8", errors="replace").lower()
    except OSError:
        return ""


def _foreground_text_indicates_other(*texts: str) -> bool:
    blob = " ".join(t for t in texts if t).lower()
    if not blob:
        return False
    if _text_indicates_lyx(blob):
        return False
    return any(token in blob for token in FOREGROUND_NOT_LYX)


def _text_indicates_lyx(text: str) -> bool:
    blob = text.lower()
    if QT_LYX_CLASS_RE.search(text):
        return True
    if re.search(r"\blyx\b", blob):
        return True
    if "org.lyx.lyx" in blob:
        return True
    return False


def _classify_foreground_text(wm_class: str, windowname: str, cmdline: str) -> str:
    """Return lyx | other | ambiguous."""
    if _foreground_text_indicates_other(wm_class, windowname, cmdline):
        return "other"
    if _text_indicates_lyx(wm_class) or _text_indicates_lyx(windowname) or _text_indicates_lyx(cmdline):
        return "lyx"
    if wm_class and "not found" not in wm_class.lower():
        if _wm_class_indicates_other_app(wm_class):
            return "other"
        if _wm_class_indicates_lyx(wm_class):
            return "lyx"
    if windowname or cmdline:
        return "ambiguous"
    return "ambiguous"


def probe_xdotool() -> dict:
    """
    Identify foreground via X11 (XWayland). Uses WM_CLASS, window name, and process cmdline
    because WM_CLASS is often missing on Wayland clients.
    """
    rc, win_id, err = _run_xdotool(["getactivewindow"])
    if rc != 0 or not win_id or not re.fullmatch(r"\d+", win_id):
        rc2, win_id, err2 = _run_xdotool(["getwindowfocus"])
        if rc2 != 0 or not win_id:
            return {
                "ok": False,
                "method": "xdotool",
                "detail": err or err2 or "no X11 active window",
            }

    wm_class = ""
    try:
        p2 = subprocess.run(
            ["xprop", "-id", win_id, "WM_CLASS"],
            capture_output=True,
            text=True,
            timeout=1.5,
        )
        if p2.returncode == 0:
            wm_class = (p2.stdout or "").strip()
    except FileNotFoundError:
        pass

    _, windowname, _ = _run_xdotool(["getactivewindow", "getwindowname"])
    if not windowname or windowname.isdigit():
        _, windowname, _ = _run_xdotool(["getwindowname", win_id])

    cmdline = ""
    pid_rc, pid_s, _ = _run_xdotool(["getwindowpid", win_id])
    if pid_rc == 0 and pid_s.isdigit():
        cmdline = _read_proc_cmdline(pid_s)

    quality = _classify_foreground_text(wm_class, windowname, cmdline)

    return {
        "ok": True,
        "method": "xdotool",
        "window_id": win_id,
        "wm_class": wm_class or "(none)",
        "windowname": windowname,
        "cmdline": cmdline[:120] if cmdline else "",
        "wm_quality": quality,
        "is_lyx": quality == "lyx",
        "signature": f"{windowname}|{wm_class}|{cmdline[:60]}",
    }


def _atspi_find_focused_in_subtree(node, depth: int = 0, max_depth: int = 50):
    import pyatspi  # type: ignore

    if depth > max_depth:
        return None
    try:
        if node.getState().contains(pyatspi.STATE_FOCUSED):
            return node
    except Exception:
        pass
    try:
        child_count = node.childCount
    except Exception:
        return None
    for i in range(child_count):
        try:
            child = node.getChildAtIndex(i)
        except Exception:
            continue
        found = _atspi_find_focused_in_subtree(child, depth + 1, max_depth)
        if found is not None:
            return found
    return None


def _node_has_focus_or_active(node) -> bool:
    import pyatspi  # type: ignore

    try:
        st = node.getState()
        return st.contains(pyatspi.STATE_FOCUSED) or st.contains(pyatspi.STATE_ACTIVE)
    except Exception:
        return False


def _node_or_ancestor_active(node) -> bool:
    """True if this node or a parent has STATE_ACTIVE (real keyboard focus chain)."""
    import pyatspi  # type: ignore

    current = node
    for _ in range(40):
        if current is None:
            break
        try:
            if current.getState().contains(pyatspi.STATE_ACTIVE):
                return True
        except Exception:
            pass
        try:
            current = current.parent
        except Exception:
            break
    return False


def _collect_focused_nodes(node, depth: int = 0, max_depth: int = 14) -> list:
    import pyatspi  # type: ignore

    found: list = []
    if depth > max_depth:
        return found
    try:
        if node.getState().contains(pyatspi.STATE_FOCUSED):
            found.append(node)
    except Exception:
        pass
    try:
        n = node.childCount
    except Exception:
        return found
    for i in range(n):
        try:
            child = node.getChildAtIndex(i)
        except Exception:
            continue
        found.extend(_collect_focused_nodes(child, depth + 1, max_depth))
    return found


def _lyx_has_stale_only_focus(lyx_app) -> bool:
    """Focused widget is only a toolbar/list item (common when editing in LyX)."""
    focused_nodes = _collect_focused_nodes(lyx_app)
    if not focused_nodes:
        return False
    return all((n.getRoleName() or "").lower() in STALE_LYX_ROLES for n in focused_nodes)


def _lyx_has_live_focus(lyx_app) -> bool:
    """
    True if LyX has real keyboard focus — not merely stale FOCUSED page tabs in the background.
    Requires STATE_ACTIVE on the focused node or an ancestor.
    """
    focused_nodes = _collect_focused_nodes(lyx_app)
    if not focused_nodes:
        return False

    try:
        import pyatspi  # type: ignore

        if lyx_app.getState().contains(pyatspi.STATE_ACTIVE):
            for node in focused_nodes:
                role = (node.getRoleName() or "").lower()
                if role not in STALE_LYX_ROLES and role in LYX_FOCUS_ROLES:
                    return True
    except Exception:
        pass

    for node in focused_nodes:
        role = (node.getRoleName() or "").lower()
        if role in STALE_LYX_ROLES:
            continue
        if role not in LYX_FOCUS_ROLES:
            continue
        if _node_or_ancestor_active(node):
            return True
        # LyX on Wayland: document has FOCUSED but not STATE_ACTIVE on ancestors.
        if role in LYX_TYPED_FOCUS_ROLES:
            try:
                import pyatspi  # type: ignore

                if node.getState().contains(pyatspi.STATE_FOCUSED):
                    return True
            except Exception:
                pass

    return False


def _any_non_lyx_app_state_active(desktop, lyx_app) -> tuple[bool, str]:
    """Another app has STATE_ACTIVE at the application level (strong foreground signal)."""
    try:
        count = desktop.childCount
    except Exception:
        return False, ""
    import pyatspi  # type: ignore

    for i in range(count):
        try:
            app = desktop.getChildAtIndex(i)
        except Exception:
            continue
        if app == lyx_app:
            continue
        name = (app.name or "").strip()
        if (name or "").lower() in SHELL_APP_NAMES:
            continue
        if is_lyx_application(name, str(getattr(app, "app_id", "") or "")):
            continue
        try:
            if app.getState().contains(pyatspi.STATE_ACTIVE):
                return True, name
        except Exception:
            continue
    return False, ""


def _lyx_atspi_is_focused(lyx_app, desktop) -> tuple[bool, str]:
    """AT-SPI path for native Wayland LyX."""
    active_other, active_name = _any_non_lyx_app_state_active(desktop, lyx_app)
    if active_other:
        return False, f"active_app:{active_name}"

    other, other_name = _other_app_claims_focus(desktop, lyx_app)
    if other:
        return False, f"other_app:{other_name}"

    if _lyx_has_live_focus(lyx_app):
        return True, "live_focus"

    return False, "no_live_focus_in_lyx"


def _find_lyx_apps(desktop) -> list:
    apps = []
    try:
        count = desktop.childCount
    except Exception:
        return apps
    for i in range(count):
        try:
            app = desktop.getChildAtIndex(i)
        except Exception:
            continue
        name = app.name or ""
        app_id = getattr(app, "app_id", None) or ""
        if is_lyx_application(name, str(app_id)):
            apps.append(app)
    return apps


def _other_app_claims_focus(desktop, lyx_app) -> tuple[bool, str]:
    """Another known app has AT-SPI keyboard focus (Cursor, Brave, Terminal, …)."""
    try:
        count = desktop.childCount
    except Exception:
        return False, ""

    for i in range(count):
        try:
            app = desktop.getChildAtIndex(i)
        except Exception:
            continue
        if app == lyx_app:
            continue
        name = (app.name or "").strip()
        lower = name.lower()
        if lower in SHELL_APP_NAMES:
            continue
        if is_lyx_application(name, str(getattr(app, "app_id", "") or "")):
            continue

        is_other = lower in OTHER_APP_NAMES
        if not is_other:
            is_other = any(
                lower == other or lower.startswith(other + " ")
                for other in OTHER_APP_NAMES
            )

        if not is_other:
            continue

        try:
            import pyatspi  # type: ignore

            if app.getState().contains(pyatspi.STATE_ACTIVE):
                return True, name
        except Exception:
            pass

        focused = _atspi_find_focused_in_subtree(app)
        if focused and _node_or_ancestor_active(focused):
            return True, name

    return False, ""


def probe_atspi() -> dict:
    try:
        import pyatspi  # type: ignore
    except ImportError:
        return {
            "ok": False,
            "method": "atspi",
            "detail": "install: sudo dnf install python3-pyatspi at-spi2-core",
        }

    try:
        desktop = pyatspi.Registry.getDesktop(0)
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "method": "atspi",
            "detail": f"cannot get desktop: {exc}",
        }

    lyx_apps = _find_lyx_apps(desktop)
    if not lyx_apps:
        return {
            "ok": True,
            "method": "atspi",
            "app_name": "",
            "is_lyx": False,
            "detail": "LyX not running",
        }

    lyx_app = lyx_apps[0]
    for app in lyx_apps:
        if (app.name or "").strip().lower() == "lyx":
            lyx_app = app
            break

    app_name = lyx_app.name or ""
    app_id = str(getattr(lyx_app, "app_id", None) or "")
    is_lyx, reason = _lyx_atspi_is_focused(lyx_app, desktop)

    focused = _atspi_find_focused_in_subtree(lyx_app)
    role = focused.getRoleName() if focused else ""
    fname = focused.name if focused else ""

    return {
        "ok": True,
        "method": "atspi",
        "app_name": app_name,
        "app_id": app_id,
        "role": role,
        "focused_name": fname,
        "lyx_live_focus": _lyx_has_live_focus(lyx_app),
        "atspi_reason": reason,
        "is_lyx": is_lyx,
        "signature": f"{app_name}|{reason}",
    }


def probe_focus() -> dict:
    """
    Hybrid focus:
    - xdotool definite other (Brave, Cursor, …) -> not LyX
    - xdotool definite LyX (Qt WM_CLASS) -> LyX
    - else AT-SPI (native Wayland LyX; ambiguous X11 window)
    """
    x = probe_xdotool()
    if x.get("ok"):
        quality = x.get("wm_quality") or _xdotool_wm_class_quality(x.get("wm_class", ""))
        if quality == "other":
            x["is_lyx"] = False
            return x
        if quality == "lyx":
            x["is_lyx"] = True
            return x

    atspi = probe_atspi()
    if x.get("ok"):
        atspi["xdotool_wm_class"] = x.get("wm_class", "")
        atspi["xdotool_windowname"] = x.get("windowname", "")
        atspi["xdotool_cmdline"] = x.get("cmdline", "")
        atspi["xdotool_quality"] = x.get("wm_quality", "ambiguous")
        if atspi.get("is_lyx") and _foreground_text_indicates_other(
            x.get("wm_class", ""),
            x.get("windowname", ""),
            x.get("cmdline", ""),
        ):
            atspi["is_lyx"] = False
            atspi["atspi_reason"] = "blocked_by_xdotool_other"
    return atspi


def is_lyx_focused() -> tuple[bool, dict]:
    info = probe_focus()
    if not info.get("ok"):
        return False, info
    return bool(info.get("is_lyx")), info


def diagnose_atspi() -> str:
    lines = ["=== xdotool (XWayland / X11 foreground) ==="]
    x = probe_xdotool()
    for key in ("wm_class", "windowname", "cmdline", "wm_quality", "is_lyx", "window_id"):
        if key in x:
            lines.append(f"  {key}: {x[key]!r}")
    if len(lines) == 1:
        lines.append(f"  {x}")
    lines.append("")
    lines.append("=== AT-SPI ===")

    try:
        import pyatspi  # type: ignore
    except ImportError:
        lines.append("  pyatspi not installed")
        return "\n".join(lines)

    desktop = pyatspi.Registry.getDesktop(0)
    for i in range(desktop.childCount):
        try:
            app = desktop.getChildAtIndex(i)
            name = app.name or "?"
            app_id = getattr(app, "app_id", "") or ""
            try:
                active = app.getState().contains(pyatspi.STATE_ACTIVE)
            except Exception:
                active = "?"
            foc = _atspi_find_focused_in_subtree(app)
            foc_desc = f" focused={foc.getRoleName()}/{foc.name!r}" if foc else ""
            lines.append(
                f"  [{i}] {name!r} active={active}{foc_desc}"
            )
        except Exception as exc:  # noqa: BLE001
            lines.append(f"  [{i}] <error: {exc}>")

    lines.append("")
    lyx_apps = _find_lyx_apps(desktop)
    if lyx_apps:
        app = lyx_apps[0]
        for a in lyx_apps:
            if (a.name or "").strip().lower() == "lyx":
                app = a
                break
        try:
            app_active = app.getState().contains(pyatspi.STATE_ACTIVE)
        except Exception as exc:  # noqa: BLE001
            app_active = str(exc)
        lines.append(f"LyX app-level STATE_ACTIVE (ignored): {app_active}")
        lines.append(f"LyX live focus (active chain): {_lyx_has_live_focus(app)}")
        ok, reason = _lyx_atspi_is_focused(app, desktop)
        lines.append(f"LyX AT-SPI verdict: {ok} ({reason})")

    lines.append("")
    focused, info = is_lyx_focused()
    lines.append(f"is_lyx_focused() -> {focused}")
    lines.append(f"  {info}")
    return "\n".join(lines)
