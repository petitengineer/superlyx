#!/usr/bin/env python3
"""Regenerate espanso-lyx-test.yml from scripts/espanso_lyx_hotstrings_data.py.

Edit espanso_lyx_hotstrings_data.py to add or change hotkeys, then run this script
(or espanso_lyx_deploy_test.sh, which runs it automatically).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
DATA_PY = SCRIPTS / "espanso_lyx_hotstrings_data.py"
YAML_OUT = SCRIPTS.parent / "espanso-lyx-test.yml"

# Literal espanso triggers that pop one lyx_deferred entry (same as schedule-pop).
STACK_POP_TRIGGERS = ("jjj", "fjf", "fjj")


def _load_data():
    spec = importlib.util.spec_from_file_location(
        "espanso_lyx_hotstrings_data", DATA_PY
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {DATA_PY}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _yaml_single_quoted(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def _apply_match(regex: str) -> str:
    return f"""  - regex: {_yaml_single_quoted(regex)}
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
    force_mode: inject
"""


def _stack_pop_match(trigger: str) -> str:
    return f"""  - trigger: {_yaml_single_quoted(trigger)}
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
"""


def emit_yaml(hotstring_regex: str, n_hotstrings: int) -> None:
    apply_matches = _apply_match(hotstring_regex)
    stack_pop_matches = "\n".join(_stack_pop_match(t) for t in STACK_POP_TRIGGERS)
    yaml = f"""# LyX espanso matches — generated from scripts/espanso_lyx_hotstrings_data.py
# Wrapper: j/f + hotstring + j/f. Pop deferred stack: jjj, fjf, or fjj.
# Regenerate: python3 scripts/gen_espanso_lyx_hotstrings.py

global_vars:
  - name: lyx_stack_file
    type: echo
    params:
      echo: "/tmp/espanso_lyx_action_stack.json"

matches:
{stack_pop_matches}

{apply_matches}"""
    YAML_OUT.write_text(yaml, encoding="utf-8")
    print(f"Wrote {YAML_OUT} ({n_hotstrings} hotstrings, regex length {len(hotstring_regex)})")


def main() -> None:
    data = _load_data()
    hotstrings = data.HOTSTRINGS
    regex = data.HOTSTRING_REGEX
    emit_yaml(regex, len(hotstrings))


if __name__ == "__main__":
    main()
