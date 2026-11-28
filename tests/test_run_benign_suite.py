"""run_benign.py must set config.SUITE from --suite before it loads the suite, so the runner record logs the right
suite (W71 Slack benign records logged "banking"; Shruti, PR #4). Offline: reads the script source, runs nothing."""

from __future__ import annotations

import ast
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run_benign.py"


def _line_of(tree: ast.Module, pred) -> int | None:
    return next((n.lineno for n in tree.body if pred(n)), None)


def test_run_benign_sets_config_suite_before_get_suite():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))

    def sets_suite(n):
        return (isinstance(n, ast.Assign) and any(
            isinstance(t, ast.Attribute) and t.attr == "SUITE" and isinstance(t.value, ast.Name) and t.value.id == "config"
            for t in n.targets) and isinstance(n.value, ast.Attribute) and n.value.attr == "suite")

    def loads_suite(n):
        return (isinstance(n, ast.Assign) and isinstance(n.value, ast.Call)
                and getattr(n.value.func, "id", None) == "get_suite")

    def parses_args(n):
        return isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and getattr(n.value.func, "attr", None) == "parse_args"

    parse, assign, load = _line_of(tree, parses_args), _line_of(tree, sets_suite), _line_of(tree, loads_suite)
    assert parse and assign and load, "expected parse_args, config.SUITE = a.suite and get_suite(...) at top level"
    assert parse < assign < load
