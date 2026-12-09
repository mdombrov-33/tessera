#!/usr/bin/env python3
"""Inspect tools without installing, starting services, or making network calls."""
import argparse
import shutil
import subprocess
import sys

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--strict', action='store_true', help='Require future development tools too')
args = p.parse_args()
if sys.version_info < (3, 10):
    print('FAIL Python 3.10+ required for the harness')
    raise SystemExit(1)
print(f'OK   Python {sys.version.split()[0]} (harness)')
missing = []
for name, command in [('git', ['git', '--version']), ('just', ['just', '--version']), ('uv', ['uv', '--version']), ('bun', ['bun', '--version']), ('go', ['go', 'version']), ('docker', ['docker', '--version']), ('Docker Compose', ['docker', 'compose', 'version'])]:
    try:
        if not shutil.which(command[0]):
            raise FileNotFoundError(command[0])
        result = subprocess.run(command, capture_output=True, text=True, timeout=5, check=True)
        line = (result.stdout.strip() or result.stderr.strip()).splitlines()[0]
        print(f'OK   {name}: {line}')
    except (FileNotFoundError, subprocess.SubprocessError, IndexError):
        missing.append(name)
        print(f'WARN {name}: not available or version check failed (future development prerequisite)')
print('No Docker daemon connectivity, runtime compatibility, or application health was verified.')
raise SystemExit(1 if args.strict and missing else 0)
