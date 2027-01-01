#!/usr/bin/env python3
"""Read-only structural verification. No external deps; no claim of product correctness."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
STATES = {"not-started", "in-progress", "paused", "blocked", "verified"}
FEATURE_FIELDS = {"id", "milestone", "title", "status", "depends_on", "specifications", "acceptance_criteria", "verification", "evidence"}


def nonempty(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def safe_path(root: Path, path: str) -> Path | None:
    if Path(path).is_absolute():
        return None
    p = (root / path).resolve()
    return p if p.is_relative_to(root.resolve()) else None


def validate_registry(data: object, root: Path) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict) or set(data) != {"schema_version", "milestones", "features"} or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        return ["Registry must have schema_version=1, milestones and features"]
    if not isinstance(data["milestones"], list) or not isinstance(data["features"], list):
        return ["milestones and features must be arrays"]
    milestones: set[str] = set()
    for m in data["milestones"]:
        if not isinstance(m, dict) or set(m) != {"id", "title", "release", "goal"} or not all(nonempty(v) for v in m.values()) or not re.fullmatch(r"M\d{2}", m["id"]):
            errors.append(f"Malformed milestone: {m!r}")
            continue
        if m["id"] in milestones:
            errors.append(f"Duplicate milestone {m['id']}")
        milestones.add(m["id"])
    features: dict[str, dict] = {}
    for f in data["features"]:
        if not isinstance(f, dict) or not FEATURE_FIELDS <= set(f) or set(f) - FEATURE_FIELDS - {"review", "blocker"}:
            errors.append("Malformed feature fields")
            continue
        fid = f["id"]
        if not isinstance(fid, str) or not re.fullmatch(r"[A-Z]{3}-\d{3}", fid):
            errors.append(f"Invalid feature id {fid!r}")
            continue
        if fid in features:
            errors.append(f"Duplicate feature {fid}")
            continue
        features[fid] = f
        if not nonempty(f["title"]) or not isinstance(f["milestone"], str) or f["milestone"] not in milestones or not isinstance(f["status"], str) or f["status"] not in STATES:
            errors.append(f"{fid}: invalid title, milestone or status")
        for field in ("depends_on", "specifications", "acceptance_criteria", "verification"):
            values = f[field]
            if not isinstance(values, list) or not all(nonempty(v) for v in values) or len(set(values)) != len(values) or (field != "depends_on" and not values):
                errors.append(f"{fid}: invalid {field}")
        if isinstance(f["specifications"], list):
            for ref in f["specifications"]:
                p = safe_path(root, ref) if isinstance(ref, str) else None
                if p is None or not p.is_file():
                    errors.append(f"{fid}: missing or unsafe specification {ref!r}")
        ev = f["evidence"]
        if not isinstance(ev, list):
            errors.append(f"{fid}: evidence must be an array")
            ev = []
        for item in ev:
            if not isinstance(item, dict) or set(item) != {"check", "command", "outcome", "reference"} or not all(nonempty(v) for v in item.values()) or item["outcome"] not in {"passed", "failed", "skipped", "blocked"}:
                errors.append(f"{fid}: malformed evidence")
        review = f.get("review")
        if review is not None and (not isinstance(review, dict) or set(review) != {"decision", "reference"} or review.get("decision") not in ("accepted", "changes-requested") or not nonempty(review.get("reference"))):
            errors.append(f"{fid}: malformed review")
        if "blocker" in f and not nonempty(f["blocker"]):
            errors.append(f"{fid}: invalid blocker")
        if f["status"] == "blocked" and not nonempty(f.get("blocker")):
            errors.append(f"{fid}: blocked without reason")
        if f["status"] == "verified":
            if not ev or not all(isinstance(x, dict) and x.get("outcome") == "passed" for x in ev):
                errors.append(f"{fid}: verified without passing evidence or has non-passing evidence")
            if not isinstance(review, dict) or review.get("decision") != "accepted" or not nonempty(review.get("reference")):
                errors.append(f"{fid}: verified without recorded accepted review")
    graph: dict[str, list[str]] = {}
    for fid, f in features.items():
        dependencies = f["depends_on"]
        deps = [d for d in dependencies if isinstance(d, str)] if isinstance(dependencies, list) else []
        graph[fid] = [d for d in deps if d in features]
        for dep in deps:
            if dep not in features:
                errors.append(f"{fid}: unknown dependency {dep}")
            elif dep == fid:
                errors.append(f"{fid}: self dependency")
            elif f["status"] == "verified" and features[dep]["status"] != "verified":
                errors.append(f"{fid}: verified before dependency {dep}")
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node: str) -> None:
        if node in visiting:
            errors.append(f"Dependency cycle involving {node}")
            return
        if node in visited:
            return
        visiting.add(node)
        for dep in graph[node]:
            visit(dep)
        visiting.remove(node)
        visited.add(node)

    for node in graph:
        visit(node)
    return errors


# GitHub-style heading slugs for the links used in this repository. Ignore fenced
# code blocks and external links. This is not a complete Markdown parser.
def headings(text: str) -> set[str]:
    result: set[str] = set()
    counts: dict[str, int] = {}
    for line in strip_fences(text).splitlines():
        m = re.match(r"^#{1,6}\s+(.+?)\s*#*\s*$", line)
        if m:
            s = re.sub(r"[^\w\- ]", "", m[1].lower()).replace(" ", "-")
            idx = counts.get(s, 0)
            counts[s] = idx + 1
            result.add(s if idx == 0 else f"{s}-{idx}")
    return result


def strip_fences(text: str) -> str:
    return re.sub(r"(?ms)^\s*```[^\n]*\n.*?^\s*```\s*$", "", text)


def validate_docs(root: Path) -> list[str]:
    errors: list[str] = []
    for p in sorted(root.rglob("*.md")):
        if any(part in {".git", "node_modules", ".venv"} for part in p.relative_to(root).parts):
            continue
        body = strip_fences(p.read_text(encoding="utf-8"))
        for m in re.finditer(r"!?\[[^\]\n]+\]\(([^)\s]+)\)", body):
            href = m[1]
            url = urlsplit(href)
            if url.scheme or url.netloc:
                continue
            path = unquote(url.path)
            target = (p.parent / path).resolve() if path else p.resolve()
            rel = p.relative_to(root)
            if not target.is_relative_to(root.resolve()) or not target.exists():
                errors.append(f"{rel}: missing or unsafe link {href}")
            elif url.fragment and target.is_file() and target.suffix.lower() == ".md" and unquote(url.fragment) not in headings(target.read_text(encoding="utf-8")):
                errors.append(f"{rel}: missing heading {href}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    root = parser.parse_args().root.resolve()
    required = (
        "AGENTS.md",
        "backend/AGENTS.md",
        "cli/AGENTS.md",
        "frontend/AGENTS.md",
        "PRODUCT.md",
        "ARCHITECTURE.md",
        "README.md",
        "Justfile",
        "LICENSE",
        "docs/README.md",
        "docs/GLOSSARY.md",
        "docs/reference/cli.md",
        "docs/deployment/releases.md",
        "cli/README.md",
        "harness/features.json",
        "harness/features.schema.json",
        "harness/handoff.md",
    )
    errors = [f"Missing {path}" for path in required if not (root / path).is_file()]
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    try:
        data = json.loads((root / "harness/features.json").read_text())
        json.loads((root / "harness/features.schema.json").read_text())
        errors += validate_registry(data, root)
        errors += validate_docs(root)
    except (OSError, ValueError) as exc:
        errors.append(str(exc))
    if errors:
        print("\n".join(f"FAIL: {e}" for e in errors), file=sys.stderr)
        return 1
    print(f"PASS: {len(data['features'])} feature records, {len(data['milestones'])} milestones, documentation links and required scaffold files.")
    print("Structural check only; application behavior and recorded evidence require separate verification.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
