#!/usr/bin/env python3
"""Generate espanso_lyx_hotstrings_data.py from Remap.ahk (run after editing AHK)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REMAP = ROOT / "Remap.ahk"
SCRIPTS = Path(__file__).resolve().parent
OUT = SCRIPTS / "espanso_lyx_hotstrings_data.py"
YAML_OUT = SCRIPTS.parent / "espanso-lyx-test.yml"

# jej (j+e+j): inject mode; keys worker -> ydotooltest.sh (other keys -> generalpaste.sh)
SCRIPT_ONLY_KEYS = frozenset({"e"})

SPECIALS: dict[str, dict] = {
    # jej: ydotooltest.sh via keys worker (spec documents intended paste/C-m/left).
    "e": {
        "pre": ["combo:ctrl:m"],
        "replace": r"\ensuremath{}",
        "immediate": ["left"],
        "deferred": [],
    },
    "ee": {
        "pre": ["combo:ctrl:m"],
        "replace": "",
        "immediate": [],
        "deferred": [["right"]],
    },
    "eb": {
        "pre": ["combo:ctrl:m"],
        "replace": "",
        "immediate": ["right"],
        "deferred": [],
    },
    ";": {
        "pre": [],
        "replace": "^{}",
        "immediate": ["up"],
        "deferred": [],
    },
    "'": {
        "pre": [],
        "replace": "_{}",
        "immediate": ["down"],
        "deferred": [],
    },
}

MOVE_MAP = {
    "left": "left",
    "right": "right",
    "up": "up",
    "down": "down",
    "tab": "tab",
    "escape": "escape",
    "enter": "enter",
    "space": "space",
    "backspace": "backspace",
}

LYX_CMD_PREFIXES = (
    "layout ",
    "command-sequence",
    "argument-",
    "paragraph-",
    "citation-",
    "branch-",
    "note-",
    "inset-",
)


def parse_moves(s: str) -> list[str]:
    if not s:
        return []
    s = s.replace("}:", "}")
    out: list[str] = []
    for m in re.finditer(r"\{(\w+)(?:\s+(\d+))?\}", s, re.I):
        name = m.group(1).lower()
        n = int(m.group(2) or 1)
        key = MOVE_MAP.get(name)
        if key:
            out.extend([key] * n)
    return out


def parse_defer(raw: str | None) -> list[list[str]]:
    if not raw:
        return []
    parts = re.findall(r'"(?:[^"\\]|\\.)*"', raw)
    return [parse_moves(p[1:-1]) for p in parts]


def extract_ahk_strings(s: str) -> list[str]:
    """Parse AHK double-quoted strings (\"\" inside -> \")."""
    out: list[str] = []
    i = 0
    while i < len(s):
        if s[i] != '"':
            i += 1
            continue
        i += 1
        buf: list[str] = []
        while i < len(s):
            if s[i] == '"':
                if i + 1 < len(s) and s[i + 1] == '"':
                    buf.append('"')
                    i += 2
                else:
                    i += 1
                    break
            else:
                buf.append(s[i])
                i += 1
        out.append("".join(buf))
    return out


def parse_hotstring_call(args_str: str) -> tuple[str, str, str | None]:
    args_str = args_str.strip()
    if not args_str:
        return "", "", None
    qs = extract_ahk_strings(args_str)
    hot = move = ""
    defer = None
    if qs:
        hot = qs[0]
        move = qs[1] if len(qs) > 1 else ""
    dm = re.search(r"\[(.*)\]\s*$", args_str, re.DOTALL)
    defer = dm.group(1) if dm else None
    return hot, move, defer


def escape_regex(s: str) -> str:
    return re.escape(s)


def yaml_single_quoted(s: str) -> str:
    """Quote for YAML single-quoted scalar (backslashes are literal)."""
    return "'" + s.replace("'", "''") + "'"


def parse_remap() -> dict[str, dict]:
    text = REMAP.read_text(encoding="utf-8", errors="replace")
    entries: dict[str, dict] = {}
    gotos: dict[str, str] = {}
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        m = re.match(r"^\t\t([A-Za-z%<>|().+\-=&;\\]+)(\d):\s*(?:;.*)?$", lines[i])
        if m:
            key, cap_digit = m.group(1), m.group(2)
            full = key + cap_digit
            i += 1
            if i < len(lines) and lines[i].strip().startswith("Goto,"):
                tgt = re.search(r"Goto,\s*(\w+)", lines[i])
                if tgt:
                    gotos[full] = tgt.group(1)
                i += 2
                continue
            if i < len(lines) and "HotstringHandler(" in lines[i]:
                call = lines[i]
                i += 1
                while i < len(lines) and not lines[i].strip().startswith("return"):
                    call += lines[i]
                    i += 1
                call_body = call.strip().rstrip(",")
                call_body = re.sub(r"\s*;.*$", "", call_body, flags=re.MULTILINE)
                inner = re.search(
                    r"HotstringHandler\((.*)\)\s*$",
                    call_body,
                    re.DOTALL,
                )
                if inner:
                    hot, move, defer = parse_hotstring_call(inner.group(1))
                    entries[full] = {
                        "key": key,
                        "hot": hot,
                        "move": move,
                        "defer_raw": defer,
                    }
        i += 1

    def resolve(full: str) -> dict | None:
        seen: set[str] = set()
        label = full
        while label in gotos:
            if label in seen:
                return None
            seen.add(label)
            label = gotos[label]
        return entries.get(label)

    hotstrings: dict[str, dict] = {k: dict(v) for k, v in SPECIALS.items()}
    for full, spec in entries.items():
        hot = spec["hot"]
        if not hot:
            continue
        r = resolve(full) if full in gotos else spec
        if not r or not r["hot"]:
            r = spec
        key = r["key"]
        entry: dict = {
            "replace": r["hot"],
            "immediate": parse_moves(r["move"]),
            "deferred": parse_defer(r["defer_raw"]),
            "pre": [],
        }
        if key.startswith("%") or r["hot"].startswith(LYX_CMD_PREFIXES):
            entry["lyx_cmd"] = r["hot"]
            entry["replace"] = ""
        hotstrings[key] = entry

    # Backward-compatibility shim: keep jjj reserved for stack-pop in Espanso.
    # If AHK still exposes j0 -> \jmath, rename it to jm for wrapper usage.
    if "j" in hotstrings and "jm" not in hotstrings:
        hotstrings["jm"] = hotstrings.pop("j")
    return hotstrings


def _alt(keys: list[str]) -> str:
    ordered = sorted(keys, key=lambda k: (-len(k), k))
    return "|".join(escape_regex(k) for k in ordered)


def _regex(keys: list[str]) -> str:
    return f"([jf])(?P<hotstring>{_alt(keys)})([jf])"


def _apply_match(regex: str, force_mode: str) -> str:
    return f"""  - regex: {yaml_single_quoted(regex)}
    word: false
    replace: "{{{{output}}}}"
    vars:
      - name: output
        type: script
        params:
          args:
            - python3
            - "%CONFIG%/match/scripts/espanso_lyx_hotstring_handler.py"
            - apply
            - "{{{{hotstring}}}}"
            - "{{{{lyx_stack_file}}}}"
    force_mode: {force_mode}
"""


def emit(hotstrings: dict[str, dict]) -> None:
    all_keys = list(hotstrings.keys())
    # Pre-action and immediate-cursor hotstrings are driven entirely by the
    # handler (paste replace, then cursor keys) and must NOT use the clipboard
    # backend: apply returns "" and global backend: clipboard would otherwise
    # paste stale clipboard content. Inject mode makes the empty replacement a
    # true no-op.
    pre_keys = [k for k in all_keys if hotstrings[k].get("pre")]
    immediate_keys = [k for k in all_keys if hotstrings[k].get("immediate")]
    inject_keys = sorted(
        set(pre_keys) | set(immediate_keys) | (SCRIPT_ONLY_KEYS & set(all_keys))
    )
    normal_keys = [k for k in all_keys if k not in inject_keys]
    regex_all = _regex(all_keys)

    lines = [
        '"""Auto-generated from Remap.ahk — do not edit; run gen_espanso_lyx_hotstrings.py."""',
        "",
        "from __future__ import annotations",
        "",
        f"HOTSTRING_REGEX = {regex_all!r}",
        "",
        "HOTSTRINGS: dict[str, dict] = {",
    ]
    for key in sorted(hotstrings.keys(), key=lambda k: (k.lower(), k)):
        spec = hotstrings[key]
        lines.append(f"    {key!r}: {repr(spec)},")
    lines.append("}")
    lines.append("")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    apply_matches = ""
    if inject_keys:
        apply_matches += _apply_match(_regex(inject_keys), "inject")
    apply_matches += _apply_match(_regex(normal_keys), "clipboard")

    yaml = f"""# LyX hotstrings from Remap.ahk (auto-generated — run scripts/gen_espanso_lyx_hotstrings.py)
# Wrapper: j/k + hotstring + j/k. Disable espanso outside LyX: espanso cmd disable

global_vars:
  - name: lyx_stack_file
    type: echo
    params:
      echo: "/tmp/espanso_lyx_action_stack.json"

matches:
  - trigger: "jjj"
    word: false
    replace: "{{{{output}}}}"
    vars:
      - name: output
        type: script
        params:
          args:
            - python3
            - "%CONFIG%/match/scripts/espanso_lyx_hotstring_handler.py"
            - schedule-pop
            - "{{{{lyx_stack_file}}}}"

{apply_matches}"""
    YAML_OUT.write_text(yaml, encoding="utf-8")
    print(f"Wrote {len(hotstrings)} hotstrings to {OUT}")
    print(f"Wrote {YAML_OUT}")
    print(f"Regex (normal) length: {len(_regex(normal_keys))}; inject keys: {inject_keys}")


def main() -> None:
    hotstrings = parse_remap()
    emit(hotstrings)


if __name__ == "__main__":
    main()
