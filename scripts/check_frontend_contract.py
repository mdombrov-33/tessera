"""Regenerate frontend API types in a temporary directory and check for drift."""

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected", type=Path, default=FRONTEND / "src/api/schema.ts")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="tessera-contract-") as directory:
        temporary = Path(directory)
        schema = temporary / "openapi.json"
        generated = temporary / "schema.ts"
        with schema.open("w") as output:
            subprocess.run(
                [sys.executable, str(ROOT / "scripts/generate_personal_openapi.py")],
                cwd=ROOT,
                stdout=output,
                check=True,
            )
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
