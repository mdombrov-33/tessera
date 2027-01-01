"""Generate a temporary OpenAPI schema for client drift checks."""

import subprocess
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def temporary_schema(*, cli: bool = False) -> Iterator[Path]:
    command = [sys.executable, str(ROOT / "scripts/generate_personal_openapi.py")]
    if cli:
        command.append("--cli")
    with tempfile.TemporaryDirectory(prefix="tessera-contract-") as directory:
        schema = Path(directory) / "openapi.json"
        with schema.open("w") as output:
            subprocess.run(command, cwd=ROOT, stdout=output, check=True)
        yield schema
