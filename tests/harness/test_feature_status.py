import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/feature_status.py"


class FeatureReportsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        (self.root / "harness/plans/active").mkdir(parents=True)
        (self.root / "spec.md").write_text("# Specification\n")

        def feature(fid, status, deps):
            return {
                "id": fid,
                "milestone": "M00",
                "title": f"Feature {fid}",
                "status": status,
                "depends_on": deps,
                "specifications": ["spec.md"],
                "acceptance_criteria": ["Required behavior"],
                "verification": ["Required check"],
                "evidence": [],
            }

        done = feature("TST-001", "verified", [])
        done["evidence"] = [
            {"check": "check", "command": "run", "outcome": "passed", "reference": "evidence"}
        ]
        done["review"] = {"decision": "accepted", "reference": "review"}
        self.data = {
            "schema_version": 1,
            "milestones": [{"id": "M00", "title": "Test", "release": "Test", "goal": "Test"}],
            "features": [
                done,
                feature("TST-002", "in-progress", ["TST-001"]),
                feature("TST-003", "not-started", ["TST-001"]),
                feature("TST-004", "not-started", ["TST-002"]),
            ],
        }
        self.save()

    def save(self):
        (self.root / "harness/features.json").write_text(json.dumps(self.data))

    def run_report(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--root", str(self.root), *args],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_feature_includes_requirements_and_dependency_without_other_records(self):
        (self.root / "harness/plans/active/TST-002.md").write_text("# Plan\n")
        result = self.run_report("feature", "TST-002")
        self.assertEqual(result.returncode, 0, result.stderr)
        for value in (
            "TST-002",
            "TST-001: verified",
            "spec.md",
            "Required behavior",
            "Required check",
            "harness/plans/active/TST-002.md",
        ):
            self.assertIn(value, result.stdout)
        self.assertNotIn("TST-003", result.stdout)

    def test_next_distinguishes_ready_from_incomplete_dependencies(self):
        result = self.run_report("next")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("TST-002  in-progress", result.stdout)
        self.assertIn("TST-003", result.stdout)
        self.assertNotIn("TST-004", result.stdout)
        self.assertNotIn("M00 Test", result.stdout)

    def test_paused_feature_is_reported_and_does_not_satisfy_dependencies(self):
        self.data["features"][1]["status"] = "paused"
        self.save()
        paused_dir = self.root / "harness/plans/paused"
        paused_dir.mkdir()
        (paused_dir / "TST-002.md").write_text("# Paused plan\n")
        result = self.run_report("next")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Paused:\n  TST-002", result.stdout)
        self.assertNotIn("TST-004", result.stdout)
        result = self.run_report("feature", "TST-002")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Paused plan: harness/plans/paused/TST-002.md", result.stdout)

    def test_status_and_unknown_feature(self):
        result = self.run_report()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("M00 Test: 1/4 verified", result.stdout)
        result = self.run_report("feature", "TST-999")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unknown feature", result.stderr)

    def test_verified_feature_shows_recorded_evidence_and_review(self):
        result = self.run_report("feature", "TST-001")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("check: passed; command: run; reference: evidence", result.stdout)
        self.assertIn("Review: accepted — review", result.stdout)

    def test_invalid_registry_fails_closed(self):
        self.data["features"][1]["depends_on"] = ["TST-999"]
        self.save()
        result = self.run_report("feature", "TST-002")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown dependency", result.stderr)
        self.assertNotIn("Acceptance criteria", result.stdout)

    def test_missing_id_fails(self):
        result = self.run_report("feature")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("requires an ID", result.stderr)


if __name__ == "__main__":
    unittest.main()
