"""Check or regenerate the Go client for the CLI identity endpoints."""

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLIENT = ROOT / "cli/internal/api/client.gen.go"
GENERATOR = "github.com/oapi-codegen/oapi-codegen/v2/cmd/oapi-codegen@v2.5.1"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected", type=Path, default=CLIENT)
    parser.add_argument(
        "--write", action="store_true", help="replace the client after generation"
    )
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="tessera-contract-") as directory:
        schema = Path(directory) / "identity.json"
        generated = Path(directory) / "client.gen.go"
        with schema.open("w") as output:
            subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts/generate_personal_openapi.py"),
                    "--cli",
                ],
                cwd=ROOT,
                stdout=output,
                check=True,
            )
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
