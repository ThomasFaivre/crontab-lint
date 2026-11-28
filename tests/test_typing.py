import ast
from pathlib import Path

import pytest

SOURCES = sorted((Path(__file__).parent.parent / "src").rglob("*.py"))


def annotations(tree: ast.AST) -> list[ast.expr]:
    """Return the annotations of the arguments, the returns and the variables."""
    found: list[ast.expr] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.arg) and node.annotation is not None:
            found.append(node.annotation)
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.returns:
            found.append(node.returns)
        elif isinstance(node, ast.AnnAssign):
            found.append(node.annotation)
    return found


# ruff and pyrefly accept object, which hides the real type.
@pytest.mark.parametrize("path", SOURCES, ids=lambda path: path.name)
def test_no_object_annotation(path: Path) -> None:
    tree = ast.parse(path.read_text())
    lines = [
        annotation.lineno
        for annotation in annotations(tree)
        for name in ast.walk(annotation)
        if isinstance(name, ast.Name) and name.id == "object"
    ]
    assert lines == []
