"""Set CF_HUMANOIDS and CF_BUTTON to the pinned checkouts for integration tests."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from characterforge.astral import paths
from characterforge.cli import canonical, ROOT

CASES = {c["case_id"]: c for c in json.loads((ROOT / "docs/foundation/cases.json").read_text())["cases"]}


class Reports(unittest.TestCase):
    def test_report_integrity_and_suites(self):
        for case_id, case in CASES.items():
            with self.subTest(case=case_id):
                report = json.loads((ROOT / "benchmarks" / (case_id + ".json")).read_bytes())
                evidence = report.pop("report_id")
                self.assertEqual(evidence, hashlib.sha256(canonical(report)).hexdigest())
                self.assertEqual(report["inputs"][case["path"]], case["model_sha256"])
                self.assertFalse(report["missing"])
                measurement = report["measurements"]
                self.assertTrue(measurement["structure"]["ok"])
                detail = measurement["replay"]["detail"]
                self.assertEqual(len(detail["motions"]), case["motion_count"])
                self.assertEqual(len(detail["transitions"]), case["transition_count"])
                self.assertEqual(sum(map(len, detail["transitions"].values())), case["sample_count"])
                self.assertEqual(report["status"], case["measured_quality"])
                if case["suite"] == "button":
                    self.assertTrue(measurement["matches_manifest_detail"])
                    self.assertEqual(measurement["available_geometry"]["triangles"], 13821)
                else:
                    self.assertTrue(measurement["matches_archive_rows"])
                    self.assertEqual(set(measurement["summary"]["failed_motions"]), set(case["failed_motions"]))

    def test_host_skill_equivalence(self):
        skill = Path("skills/character-engineering/SKILL.md")
        self.assertEqual((ROOT / ".agents" / skill).read_bytes(), (ROOT / ".claude" / skill).read_bytes())


@unittest.skipUnless(os.getenv("CF_HUMANOIDS") and os.getenv("CF_BUTTON"), "requires pinned Workshop checkouts")
class ClientIsolation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.client = Path(tmp.name) / "client"
        self.cache = Path(tmp.name) / "reports"

    def fixture(self, case_id):
        self.case_id = case_id
        case = CASES[case_id]
        source = Path(os.environ["CF_BUTTON" if case["suite"] == "button" else "CF_HUMANOIDS"])
        subprocess.run(["git", "clone", "-q", "--local", "--no-checkout", str(source), str(self.client)], check=True)
        subprocess.run(["git", "-C", self.client, "update-ref", "HEAD", case["revision"]], check=True)
        for path in paths(case):
            (self.client / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / path, self.client / path)
        return (self.client / case["path"]).parent

    def invoke(self, operation, code):
        proc = subprocess.run([ROOT / "cf", operation, "--case", self.case_id, "--client",
                               self.client, "--cache", self.cache], capture_output=True)
        self.assertEqual(proc.returncode, code, proc.stdout[-500:] + proc.stderr)
        return json.loads(proc.stdout)

    def test_missing_wings(self):
        stage = self.fixture("button-modular")
        (stage / "wings.glb").unlink()
        report = self.invoke("evaluate", 3)
        self.assertIn(str((stage / "wings.glb").relative_to(self.client)), report["missing"])
        self.assertNotIn("replay", report["measurements"])

    def test_manifest_alone(self):
        stage = self.fixture("birdsong-replacement")
        (stage / "model.glb").unlink()
        (stage / "check-final.txt").unlink()
        report = self.invoke("evaluate", 3)
        self.assertEqual(report["measurements"], {"manifest": {
            "model_sha256": CASES[self.case_id]["model_sha256"], "status": "validated"}})

    def test_archive_without_body(self):
        stage = self.fixture("birdsong-replacement")
        (stage / "model.glb").unlink()
        report = self.invoke("evaluate", 3)
        self.assertEqual(report["measurements"]["archive"]["failed_motions"]["knitting"], [35, 1])
        self.assertNotIn("replay", report["measurements"])

    def test_cache_reuse_and_stale_hash(self):
        stage = self.fixture("button-modular")
        first = self.invoke("inspect", 0)
        self.assertEqual(first, self.invoke("inspect", 0))
        (stage / "model.glb").write_bytes(b"changed candidate")
        self.assertIn("differs from pin", self.invoke("inspect", 4)["reason"])

    def test_tampered_cache(self):
        self.fixture("angler-replacement")
        report = self.invoke("inspect", 0)
        report["measurements"] = {}
        (self.cache / (report["input_key"] + ".json")).write_bytes(canonical(report))
        self.assertIn("integrity", self.invoke("inspect", 4)["reason"])

    def test_changed_workshop(self):
        self.fixture("angler-replacement")
        (self.client / "workshop/geometry.py").write_text("raise SystemExit()")
        self.assertIn("geometry.py", self.invoke("evaluate", 4)["reason"])

    def check_live_replay(self, case_id, exit_code):
        self.fixture(case_id)
        actual = self.invoke("evaluate", exit_code)
        saved = json.loads((ROOT / "benchmarks" / (case_id + ".json")).read_bytes())
        self.assertEqual(actual["inputs"], saved["inputs"])
        self.assertEqual(actual["measurements"], saved["measurements"])

    def test_angler_replay(self):
        self.check_live_replay("angler-replacement", 0)

    def test_birdsong_replay(self):
        self.check_live_replay("birdsong-replacement", 2)

    def test_button_replay(self):
        self.check_live_replay("button-modular", 0)

    def test_wrong_revision(self):
        self.fixture("button-modular")
        subprocess.run(["git", "-C", self.client, "update-ref", "HEAD", "HEAD^"], check=True)
        self.assertIn("revision differs", self.invoke("inspect", 4)["reason"])

    def test_cache_inside_client_refused(self):
        self.fixture("button-modular")
        self.cache = self.client / "reports"
        self.assertIn("outside the client", self.invoke("inspect", 4)["reason"])
        self.assertFalse(self.cache.exists())
