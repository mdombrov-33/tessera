# Only real, implemented scaffold commands. Add product recipes with product code.
default:
    @just --list

doctor:
    python3 scripts/doctor.py

check-harness:
    python3 scripts/check_harness.py

test-harness:
    python3 -m unittest discover -s tests/harness -v

check: check-harness test-harness

status:
    python3 scripts/feature_status.py

bootstrap:
    bash scripts/bootstrap.sh
