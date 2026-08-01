"""Deterministic source parsing: list functions/classes with signatures and line spans.

Tries tree-sitter first; falls back to the stdlib `ast` module if tree-sitter is
unavailable or fails to parse. No LLM is involved -- for a given source string this
tool always returns the same result.
"""

from __future__ import annotations

import ast
import dataclasses
from pathlib import Path

try:
    import tree_sitter_python as tspython
    from tree_sitter import Language, Parser

    _PY_LANGUAGE = Language(tspython.language())
    _TREE_SITTER_AVAILABLE = True
except Exception:
    _TREE_SITTER_AVAILABLE = False


@dataclasses.dataclass
class CodeSymbol:
    name: str
    kind: str  # "function" | "method" | "class"
    signature: str
    start_line: int
    end_line: int

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)


def parse_code(path: str | None = None, source: str | None = None) -> list[dict]:
    """Return `{name, kind, signature, start_line, end_line}` for each top-level
    and nested function/class in the given file or source string.

    Exactly one of `path` or `source` should be provided; if both are given,
    `source` wins and `path` is used only for error messages.
    """
    if source is None:
        if path is None:
            raise ValueError("parse_code requires a 'path' or 'source' argument")
        source = Path(path).read_text(encoding="utf-8")

    label = path or "<source>"

    if _TREE_SITTER_AVAILABLE:
        try:
            return [s.to_dict() for s in _parse_with_tree_sitter(source)]
        except Exception:
            pass
    return [s.to_dict() for s in _parse_with_ast(source, label)]


def _parse_with_tree_sitter(source: str) -> list[CodeSymbol]:
    parser = Parser(_PY_LANGUAGE)
    source_bytes = source.encode("utf-8")
    tree = parser.parse(source_bytes)
    symbols: list[CodeSymbol] = []

    def node_text(node) -> str:
        return source_bytes[node.start_byte : node.end_byte].decode("utf-8")

    def visit(node, in_class: bool) -> None:
        for child in node.children:
            if child.type == "function_definition":
                name_node = child.child_by_field_name("name")
                params_node = child.child_by_field_name("parameters")
                return_type_node = child.child_by_field_name("return_type")
                is_async = child.children[0].type == "async" if child.children else False
                name = node_text(name_node) if name_node else "<anonymous>"
                params = node_text(params_node) if params_node else "()"
                prefix = "async def" if is_async else "def"
                signature = f"{prefix} {name}{params}"
                if return_type_node:
                    signature += f" -> {node_text(return_type_node)}"
                symbols.append(
                    CodeSymbol(
                        name=name,
                        kind="method" if in_class else "function",
                        signature=signature,
                        start_line=child.start_point[0] + 1,
                        end_line=child.end_point[0] + 1,
                    )
                )
                body = child.child_by_field_name("body")
                if body is not None:
                    visit(body, in_class=False)
            elif child.type == "class_definition":
                name_node = child.child_by_field_name("name")
                superclasses_node = child.child_by_field_name("superclasses")
                name = node_text(name_node) if name_node else "<anonymous>"
                signature = f"class {name}"
                if superclasses_node:
                    signature += node_text(superclasses_node)
                symbols.append(
                    CodeSymbol(
                        name=name,
                        kind="class",
                        signature=signature,
                        start_line=child.start_point[0] + 1,
                        end_line=child.end_point[0] + 1,
                    )
                )
                body = child.child_by_field_name("body")
                if body is not None:
                    visit(body, in_class=True)
            else:
                visit(child, in_class)

    visit(tree.root_node, in_class=False)
    return symbols


def _parse_with_ast(source: str, label: str) -> list[CodeSymbol]:
    tree = ast.parse(source, filename=label)
    symbols: list[CodeSymbol] = []

    def signature_for(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
        prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
        params = ast.unparse(node.args)
        signature = f"{prefix} {node.name}({params})"
        if node.returns is not None:
            signature += f" -> {ast.unparse(node.returns)}"
        return signature

    class Visitor(ast.NodeVisitor):
        def __init__(self) -> None:
            self._class_depth = 0

        def visit_ClassDef(self, node: ast.ClassDef) -> None:
            bases = ", ".join(ast.unparse(b) for b in node.bases)
            signature = f"class {node.name}({bases})" if bases else f"class {node.name}"
            symbols.append(
                CodeSymbol(
                    name=node.name,
                    kind="class",
                    signature=signature,
                    start_line=node.lineno,
                    end_line=node.end_lineno or node.lineno,
                )
            )
            self._class_depth += 1
            self.generic_visit(node)
            self._class_depth -= 1

        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            self._record_function(node)

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
            self._record_function(node)

        def _record_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
            symbols.append(
                CodeSymbol(
                    name=node.name,
                    kind="method" if self._class_depth > 0 else "function",
                    signature=signature_for(node),
                    start_line=node.lineno,
                    end_line=node.end_lineno or node.lineno,
                )
            )
            self.generic_visit(node)

    Visitor().visit(tree)
    return symbols
