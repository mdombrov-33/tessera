#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
python3 scripts/doctor.py
python3 scripts/check_harness.py
python3 -m unittest discover -s tests/harness -v
printf '\nScaffold checks complete. No dependencies or application services were installed.\n'
