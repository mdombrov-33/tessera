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


def imported_modules(source: str, package: str) -> set[str]:
    imports: set[str] = set()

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

        imports.update(modules)

    return imports


def find_violations(source: str, package: str) -> list[str]:
    return sorted(module for module in imported_modules(source, package) if is_forbidden(module))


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


def private_domain_imports(source: str, package: str) -> list[str]:
    prefix = "tessera_backend.domains."
    owner = package.removeprefix(prefix).split(".")[0]
    violations = []
    for name in imported_modules(source, package):
        if not name.startswith(prefix):
            continue
        parts = name.removeprefix(prefix).split(".")
        if len(parts) >= 2 and parts[0] != owner and parts[1] in {"models", "repository"}:
            violations.append(name)
    return sorted(violations)


def test_domain_persistence_is_private() -> None:
    violations: list[str] = []
    for path in DOMAIN_ROOT.rglob("*.py"):
        package = ".".join(path.parent.relative_to(SOURCE_ROOT).parts)
        violations.extend(
            f"{path}: {name}" for name in private_domain_imports(path.read_text(), package)
        )
    assert not violations, "\n".join(violations)


@pytest.mark.parametrize(
    "source",
    [
        "from tessera_backend.domains.identity.models import Project",
        "from ..identity import repository",
        "import tessera_backend.domains.identity.repository",
    ],
)
def test_private_import_guard_detects_other_domain_persistence(source: str) -> None:
    assert private_domain_imports(source, "tessera_backend.domains.evidence")


def test_private_import_guard_allows_own_repository_and_public_identity() -> None:
    assert not private_domain_imports(
        "from .repository import EvidenceRepository\n"
        "from ..identity.projects import require_project_access",
        "tessera_backend.domains.evidence",
    )


def test_http_adapters_do_not_access_domain_persistence() -> None:
    violations: list[str] = []
    api_root = DOMAIN_ROOT.parent / "api"
    for path in api_root.rglob("*.py"):
        package = ".".join(path.parent.relative_to(SOURCE_ROOT).parts)
        violations.extend(
            f"{path}: {name}" for name in private_domain_imports(path.read_text(), package)
        )
    assert not violations, "\n".join(violations)
