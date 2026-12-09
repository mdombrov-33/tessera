import ast
from importlib.util import resolve_name
from pathlib import Path

import pytest

SOURCE_ROOT = Path(__file__).resolve().parents[2] / "src"
DOMAIN_ROOT = SOURCE_ROOT / "tessera_backend" / "domains"

FORBIDDEN_PREFIXES = (
    "fastapi",
    "starlette",
    "tessera_backend.api",
)


def is_forbidden(module: str) -> bool:
    return any(module == prefix or module.startswith(f"{prefix}.") for prefix in FORBIDDEN_PREFIXES)


def find_violations(source: str, package: str) -> list[str]:
    violations: list[str] = []

    for node in ast.walk(ast.parse(source)):
        modules: list[str] = []

        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]

        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""

            if node.level:
                base = resolve_name(
                    "." * node.level + base,
                    package,
                )

            modules = [
                base,
                *(f"{base}.{alias.name}" for alias in node.names),
            ]

        violations.extend(module for module in modules if is_forbidden(module))

    return violations


def test_domains_do_not_import_http_layer() -> None:
    violations: list[str] = []
    files = list(DOMAIN_ROOT.rglob("*.py"))

    assert files, "Domain package is missing"

    for path in files:
        package = ".".join(path.parent.relative_to(SOURCE_ROOT).parts)

        for module in find_violations(path.read_text(), package):
            violations.append(f"{path}: imports {module}")

    assert not violations, "\n".join(violations)


@pytest.mark.parametrize(
    "source",
    [
        "import fastapi",
        "from starlette.requests import Request",
        "from tessera_backend.api import app",
        "from tessera_backend import api",
        "from .. import api",
    ],
)
def test_guardrail_detects_forbidden_imports(source: str) -> None:
    assert find_violations(source, "tessera_backend.domains")


def test_guardrail_allows_standard_library_imports() -> None:
    assert not find_violations(
        "from datetime import datetime",
        "tessera_backend.domains",
    )
