#!/usr/bin/env python3
"""Generate espanso YAML with one regex rule per hotstring."""

from __future__ import annotations

import re
from pathlib import Path

from espanso_lyx_hotstrings_data import HOTSTRINGS

ROOT = Path(__file__).resolve().parent.parent
YAML_OUT = ROOT / "espanso-lyx-test-split.yml"


def yaml_single_quoted(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def build_regex(key: str) -> str:
    return rf"([jf])(?P<hotstring>{re.escape(key)})([jf])"


def main() -> None:
    keys = sorted(HOTSTRINGS.keys(), key=lambda k: (k.lower(), k))

    lines: list[str] = [
        "# LyX hotstrings split mode (one regex per hotstring)",
        "# Auto-generated — run scripts/gen_espanso_lyx_hotstrings_split.py",
        "",
        "global_vars:",
        "  - name: lyx_stack_file",
        "    type: echo",
        "    params:",
        '      echo: "/tmp/espanso_lyx_action_stack.json"',
        "",
        "matches:",
        '  - trigger: "jjj"',
        "    word: false",
        '    replace: "{{output}}"',
        "    vars:",
        "      - name: output",
        "        type: script",
        "        params:",
        "          args:",
        "            - python3",
        '            - "%CONFIG%/match/scripts/espanso_lyx_hotstring_handler.py"',
        "            - schedule-pop",
        '            - "{{lyx_stack_file}}"',
        "",
    ]

    for key in keys:
        regex = build_regex(key)
        lines.extend(
            [
                f"  - regex: {yaml_single_quoted(regex)}",
                "    word: false",
                '    replace: "{{output}}"',
                "    vars:",
                "      - name: output",
                "        type: script",
                "        params:",
                "          args:",
                "            - python3",
                '            - "%CONFIG%/match/scripts/espanso_lyx_hotstring_handler.py"',
                "            - apply",
                '            - "{{hotstring}}"',
                '            - "{{lyx_stack_file}}"',
                "    force_mode: clipboard",
                "",
            ]
        )

    YAML_OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote split YAML with {len(keys)} regex rules to {YAML_OUT}")


if __name__ == "__main__":
    main()
