import copy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from check_harness import validate_docs, validate_registry  # noqa: E402


class RegistryTests(unittest.TestCase):
    def setUp(self):
        def feature(fid, dependencies):
            return {
                "id": fid,
                "milestone": "M00",
                "title": f"Test feature {fid}",
                "status": "not-started",
                "depends_on": dependencies,
                "specifications": ["README.md"],
                "acceptance_criteria": ["Fixture behavior"],
                "verification": ["Fixture check"],
                "evidence": [],
            }

        self.data = {
            "schema_version": 1,
            "milestones": [
                {
                    "id": "M00",
                    "title": "Test milestone",
                    "release": "Test",
                    "goal": "Validate registry rules",
                }
            ],
            "features": [
                feature("TST-001", []),
                feature("TST-002", ["TST-001"]),
            ],
        }

    def test_valid_registry(self):
        self.assertEqual([], validate_registry(self.data, ROOT))

    def test_duplicate_feature(self):
        self.data["features"].append(copy.deepcopy(self.data["features"][0]))
        self.assertTrue(
            any("Duplicate feature" in e for e in validate_registry(self.data, ROOT))
        )

    def test_unknown_dependency(self):
        self.data["features"][0]["depends_on"] = ["ZZZ-999"]
        self.assertTrue(
            any("unknown dependency" in e for e in validate_registry(self.data, ROOT))
        )

    def test_cycle(self):
        self.data["features"][0]["depends_on"] = [self.data["features"][1]["id"]]
        self.assertTrue(any("cycle" in e for e in validate_registry(self.data, ROOT)))

    def test_missing_evidence_review_and_dependency(self):
        self.data["features"][1]["status"] = "verified"
        result = "\n".join(validate_registry(self.data, ROOT))
        self.assertIn("without passing evidence", result)
        self.assertIn("without recorded accepted review", result)
        self.assertIn("before dependency", result)

    def test_blocked_without_reason(self):
        self.data["features"][0]["status"] = "blocked"
        self.assertTrue(
            any(
                "blocked without reason" in e
                for e in validate_registry(self.data, ROOT)
            )
        )

    def test_missing_specification(self):
        self.data["features"][0]["specifications"] = ["does-not-exist.md"]
        self.assertTrue(
            any(
                "missing or unsafe specification" in e
                for e in validate_registry(self.data, ROOT)
            )
        )

    def test_unsafe_specification(self):
        self.data["features"][0]["specifications"] = ["../outside.md"]
        self.assertTrue(
            any(
                "missing or unsafe specification" in e
                for e in validate_registry(self.data, ROOT)
            )
        )


class DocTests(unittest.TestCase):
    def test_missing_component_guide_fails_harness(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, ROOT / "scripts/check_harness.py", "--root", directory],
                capture_output=True,
                text=True,
            )
            self.assertEqual(1, result.returncode)
            self.assertIn("Missing cli/AGENTS.md", result.stderr)
            self.assertIn("Missing harness/handoff.md", result.stderr)

    def test_valid_links(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a.md").write_text(
                "# A\n\n[link](b.md#section)\n```md\n[example](not-real.md)\n```\n"
            )
            (root / "b.md").write_text("# Section\n")
            self.assertEqual([], validate_docs(root))

    def test_broken_links_and_heading(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a.md").write_text("[missing](missing.md)\n[bad](b.md#wrong)\n")
            (root / "b.md").write_text("# Section\n")
            self.assertEqual(2, len(validate_docs(root)))


if __name__ == "__main__":
    unittest.main()
