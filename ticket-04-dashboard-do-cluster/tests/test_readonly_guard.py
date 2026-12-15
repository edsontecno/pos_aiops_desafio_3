"""Guarda estática garantindo que o código do projeto não invoca operações de escrita no SDK K8s."""

import ast
from pathlib import Path

FORBIDDEN_METHOD_PREFIXES = (
    "create_",
    "patch_",
    "replace_",
    "delete_",
    "connect_",
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TARGET_PATHS = [
    PROJECT_ROOT / "k8s",
    PROJECT_ROOT / "app.py",
]


def _iter_python_files():
    for target in TARGET_PATHS:
        if target.is_file() and target.suffix == ".py":
            yield target
        elif target.is_dir():
            yield from sorted(target.rglob("*.py"))


def test_no_mutating_k8s_sdk_calls_in_source():
    violations: list[str] = []

    for py_file in _iter_python_files():
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                if node.attr.startswith(FORBIDDEN_METHOD_PREFIXES):
                    violations.append(
                        f"{py_file.relative_to(PROJECT_ROOT)}:{node.lineno} -> .{node.attr}"
                    )

    assert not violations, (
        "Chamadas de mutação do SDK Kubernetes detectadas no código-fonte:\n"
        + "\n".join(violations)
    )
