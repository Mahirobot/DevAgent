"""known source -> expected function/class list, for both the tree-sitter path
and the stdlib-ast fallback path."""

from __future__ import annotations

import pytest

import devagent.tools.parse_code as parse_code_module
from devagent.tools.parse_code import parse_code

SOURCE = '''
def add(a, b):
    return a + b


class Greeter:
    def greet(self, name):
        return f"hi {name}"

    async def greet_async(self, name):
        return f"hi {name}"
'''

EXPECTED_NAMES = {"add", "Greeter", "greet", "greet_async"}
EXPECTED_KINDS = {
    "add": "function",
    "Greeter": "class",
    "greet": "method",
    "greet_async": "method",
}


def test_parse_code_finds_functions_and_classes():
    symbols = parse_code(source=SOURCE)
    by_name = {s["name"]: s for s in symbols}

    assert set(by_name) == EXPECTED_NAMES
    for name, kind in EXPECTED_KINDS.items():
        assert by_name[name]["kind"] == kind

    assert by_name["add"]["signature"] == "def add(a, b)"
    assert by_name["greet_async"]["signature"] == "async def greet_async(self, name)"


def test_parse_code_line_spans_are_sane():
    symbols = parse_code(source=SOURCE)
    for symbol in symbols:
        assert symbol["start_line"] <= symbol["end_line"]
        assert symbol["start_line"] >= 1


def test_parse_code_reads_from_path(tmp_path):
    file_path = tmp_path / "mod.py"
    file_path.write_text("def solo():\n    pass\n", encoding="utf-8")

    symbols = parse_code(path=str(file_path))

    assert [s["name"] for s in symbols] == ["solo"]


def test_parse_code_requires_path_or_source():
    with pytest.raises(ValueError):
        parse_code()


def test_ast_fallback_matches_tree_sitter(monkeypatch):
    monkeypatch.setattr(parse_code_module, "_TREE_SITTER_AVAILABLE", False)

    symbols = parse_code_module.parse_code(source=SOURCE)
    by_name = {s["name"]: s for s in symbols}

    assert set(by_name) == EXPECTED_NAMES
    for name, kind in EXPECTED_KINDS.items():
        assert by_name[name]["kind"] == kind
    assert by_name["greet_async"]["signature"] == "async def greet_async(self, name)"
