#!/usr/bin/env python3
"""Report feature states and dependency-ready work without modifying files."""
import json
from pathlib import Path
from check_harness import validate_registry

root = Path(__file__).resolve().parents[1]
data = json.loads((root / 'harness/features.json').read_text())
errors = validate_registry(data, root)
if errors:
    raise SystemExit('\n'.join(errors))
features = data['features']
verified = {f['id'] for f in features if f['status'] == 'verified'}
for m in data['milestones']:
    rows = [f for f in features if f['milestone'] == m['id']]
    n = sum(f['status'] == 'verified' for f in rows)
    print(f"{m['id']} {m['title']}: {n}/{len(rows)} verified")
print('\nDependency-ready (not an authorization to start):')
for f in features:
    if f['status'] == 'not-started' and set(f['depends_on']) <= verified:
        print(f"  {f['id']}  {f['title']}")
print('\nIn progress / blocked:')
for f in features:
    if f['status'] in ('in-progress', 'blocked'):
        print(f"  {f['id']}  {f['status']}  {f['title']} {f.get('blocker', '')}")
