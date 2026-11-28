import ast
from pathlib import Path

import pytest

SOURCES = sorted((Path(__file__).parent.parent / "src").rglob("*.py"))


def undocumented(path: Path) -> list[str]:
    """Return the class attributes and enum members without a docstring after them."""
    found: list[str] = []
    for cls in ast.walk(ast.parse(path.read_text())):
        if not isinstance(cls, ast.ClassDef):
            continue
        enum = any(isinstance(base, ast.Name) and base.id.endswith("Enum") for base in cls.bases)
        for node, following in zip(cls.body, [*cls.body[1:], None], strict=True):
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                name = node.target.id
            elif enum and isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                name = node.targets[0].id
            else:
                continue
            documented = isinstance(following, ast.Expr) and isinstance(
                following.value, ast.Constant
            )
            if not documented:
                found.append(f"{cls.name}.{name}")
    return found


# ruff checks the docstrings of the modules, classes and functions, but not
# those of the attributes.
@pytest.mark.parametrize("path", SOURCES, ids=lambda path: path.name)
def test_attributes_have_docstrings(path: Path) -> None:
    assert undocumented(path) == []
