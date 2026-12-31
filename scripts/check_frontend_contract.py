"""Regenerate frontend API types in a temporary directory and check for drift."""

import argparse
import subprocess
import sys
from pathlib import Path

from contract_schema import ROOT, temporary_schema

FRONTEND = ROOT / "frontend"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected", type=Path, default=FRONTEND / "src/api/schema.ts")
    args = parser.parse_args()
    with temporary_schema() as schema:
        generated = schema.with_name("schema.ts")
        subprocess.run(
            [
                str(FRONTEND / "node_modules/.bin/openapi-typescript"),
                str(schema),
                "-o",
                str(generated),
            ],
            cwd=FRONTEND,
            check=True,
        )
        if generated.read_bytes() != args.expected.read_bytes():
            print(
                "Frontend API types are out of date; regenerate them as described in docs/development/verification.md.",
                file=sys.stderr,
            )
            return 1
    print("Frontend API types match the generated personal/shared contract.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
