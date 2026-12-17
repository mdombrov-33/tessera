#!/usr/bin/env python3
"""Read-only reports from the authoritative feature registry."""

import argparse
import json
from pathlib import Path

from check_harness import validate_registry


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    parser.add_argument(
        "report", nargs="?", choices=("status", "next", "feature"), default="status"
    )
    parser.add_argument("id", nargs="?", help="feature ID (required for feature)")
    args = parser.parse_args()
    if (args.report == "feature") != (args.id is not None):
        parser.error("feature requires an ID; other reports take no ID")

    root = args.root.resolve()
    try:
        data = json.loads((root / "harness/features.json").read_text())
        errors = validate_registry(data, root)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Cannot read registry: {exc}\n")
    if errors:
        parser.exit(1, "\n".join(errors) + "\n")

    features = data["features"]
    by_id = {feature["id"]: feature for feature in features}
    verified = {feature["id"] for feature in features if feature["status"] == "verified"}

    if args.report == "feature":
        feature = by_id.get(args.id)
        if feature is None:
            parser.exit(1, f"Unknown feature: {args.id}\n")
        print(
            f"{feature['id']} — {feature['title']}\nStatus: {feature['status']}\nMilestone: {feature['milestone']}"
        )
        if feature.get("blocker"):
            print(f"Blocker: {feature['blocker']}")
        print("Dependencies:")
        for dep in feature["depends_on"]:
            print(f"  {dep}: {by_id[dep]['status']} — {by_id[dep]['title']}")
        if not feature["depends_on"]:
            print("  None")
        for field, heading in (
            ("specifications", "Specifications"),
            ("acceptance_criteria", "Acceptance criteria"),
            ("verification", "Verification requirements"),
        ):
            print(f"{heading}:")
            for item in feature[field]:
                print(f"  - {item}")
        print("Evidence:")
        for evidence in feature["evidence"]:
            print(
                f"  - {evidence['check']}: {evidence['outcome']}"
                f"; command: {evidence['command']}; reference: {evidence['reference']}"
            )
        if not feature["evidence"]:
            print("  None recorded")
        if review := feature.get("review"):
            print(f"Review: {review['decision']} — {review['reference']}")
        else:
            print("Review: None recorded")
        for state in ("active", "paused", "completed"):
            path = Path("harness/plans") / state / f"{feature['id']}.md"
            if (root / path).is_file():
                print(f"{state.capitalize()} plan: {path}")
        return 0

    if args.report == "status":
        for milestone in data["milestones"]:
            rows = [feature for feature in features if feature["milestone"] == milestone["id"]]
            count = sum(feature["status"] == "verified" for feature in rows)
            print(f"{milestone['id']} {milestone['title']}: {count}/{len(rows)} verified")
        print()
    print("In progress / blocked:")
    current = [feature for feature in features if feature["status"] in ("in-progress", "blocked")]
    for feature in current:
        print(
            f"  {feature['id']}  {feature['status']}  {feature['title']}"
            + (f" — {feature['blocker']}" if feature.get("blocker") else "")
        )
    if not current:
        print("  None")
    print("\nPaused:")
    paused = [feature for feature in features if feature["status"] == "paused"]
    for feature in paused:
        print(f"  {feature['id']}  {feature['title']}")
    if not paused:
        print("  None")
    print("\nDependency-ready (not an authorization to start):")
    ready = [
        feature
        for feature in features
        if feature["status"] == "not-started" and set(feature["depends_on"]) <= verified
    ]
    for feature in ready:
        print(f"  {feature['id']}  {feature['title']}")
    if not ready:
        print("  None")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
