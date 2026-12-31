"""Check or regenerate the Go client for the CLI identity endpoints."""

import argparse
import subprocess
import sys
from pathlib import Path

from contract_schema import ROOT, temporary_schema

CLIENT = ROOT / "cli/internal/api/client.gen.go"
GENERATOR = "github.com/oapi-codegen/oapi-codegen/v2/cmd/oapi-codegen@v2.5.1"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected", type=Path, default=CLIENT)
    parser.add_argument(
        "--write", action="store_true", help="replace the client after generation"
    )
    args = parser.parse_args()

    with temporary_schema(cli=True) as schema:
        generated = schema.with_name("client.gen.go")
        subprocess.run(
            [
                "go",
                "run",
                GENERATOR,
                "-generate",
                "types,client",
                "-package",
                "api",
                "-o",
                str(generated),
                str(schema),
            ],
            cwd=ROOT / "cli",
            check=True,
        )
        if args.write:
            args.expected.write_bytes(generated.read_bytes())
            print(f"Regenerated {args.expected}.")
            return 0
        if (
            not args.expected.is_file()
            or generated.read_bytes() != args.expected.read_bytes()
        ):
            print(
                "Go API client is out of date. Run backend/.venv/bin/python "
                "scripts/check_cli_contract.py --write.",
                file=sys.stderr,
            )
            return 1
    print("Go API client matches the generated CLI identity contract.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
