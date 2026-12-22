import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from RUNTIME.engine import WEIGHTS
from RUNTIME.final_review import assess


class FinalReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = Path(tmp.name)
        self.artifact, self.log, self.manifest = (d / x for x in ("code.py", "test.log", "packet.json"))
        self.artifact.write_text("print(42)\n")
        self.log.write_text("Ran 1 test\nOK\n")
        self.roster = dict(artifact=self.artifact, log=self.log, author="author", primary="antigravity",
                           fallback="second-reviewer", auditor="final-auditor")
        sha = {name + "_sha256": hashlib.sha256(path.read_bytes()).hexdigest()
               for name, path in (("artifact", self.artifact), ("log", self.log))}
        self.primary = dict(reviewer="antigravity", status="PASS", command="python -m unittest",
                            tests=1, failures=0, **sha)
        self.packet = dict(attempts=[self.primary], rounds=1, audit=dict(
            auditor="final-auditor", reviewer="antigravity", scores=list(WEIGHTS), open_findings=[],
            evidence_complete=True, regression_clear=True, audit_approved=True,
            technical_gate="PASS", domain_gate="PASS", **sha))

    def check_decision(self, expected):
        self.assertEqual(assess(self.packet, **self.roster)["decision"], expected)

    def test_primary(self):
        self.check_decision("PASS")

    def test_fallback_on_unavailable_or_quota(self):
        self.packet["audit"]["reviewer"] = "second-reviewer"
        for status in ("UNAVAILABLE", "QUOTA"):
            with self.subTest(status=status):
                self.packet["attempts"] = [
                    dict(reviewer="antigravity", status=status, reason="primary not usable"),
                    dict(self.primary, reviewer="second-reviewer")]
                self.check_decision("PASS")

    def test_wait_for_fallback(self):
        self.packet["attempts"] = [dict(reviewer="antigravity", status="QUOTA", reason="limit")]
        self.check_decision("BLOCKED")

    def test_reviewer_failure_cannot_be_overridden(self):
        self.primary["status"] = "FAIL"
        self.check_decision("NOT PASS")
        self.packet["attempts"].append(dict(self.primary, reviewer="second-reviewer", status="PASS"))
        self.check_decision("NOT PASS")

    def test_self_review(self):
        self.roster["author"] = "AntiGravity"
        self.check_decision("NOT PASS")

    def test_artifact_or_log_changed(self):
        artifact = self.artifact.read_bytes()
        self.artifact.write_text("modified")
        self.check_decision("NOT PASS")
        self.artifact.write_bytes(artifact)
        self.log.write_text("modified")
        self.check_decision("NOT PASS")

    def test_missing_log(self):
        self.log.unlink()
        self.check_decision("BLOCKED")

    def test_missing_or_stale_audit(self):
        audit = self.packet.pop("audit")
        self.check_decision("BLOCKED")
        self.packet["audit"] = dict(audit, reviewer="different-reviewer")
        self.check_decision("NOT PASS")

    def test_core_score_recheck_and_open_findings_preserved(self):
        audit = self.packet["audit"]
        for patch in ({"scores": [0] * 7}, {"regression_clear": False}, {"open_findings": ["MAJOR"]}):
            with self.subTest(patch=patch):
                self.packet["audit"] = dict(audit, **patch)
                self.check_decision("NOT PASS")

    def test_bad_counts(self):
        for count in (False, True, -1, 0, "1"):
            with self.subTest(count=count):
                self.primary["tests"] = count
                self.check_decision("NOT PASS")

    def test_cli_gate_and_exit_codes(self):
        args = [sys.executable, "-m", "RUNTIME.final_review", "--packet", str(self.manifest)]
        for key, value in self.roster.items():
            args += ["--" + key, str(value)]
        for packet, code in ((self.packet, 0), (dict(self.packet, attempts=[]), 2), ({}, 1)):
            with self.subTest(code=code):
                self.manifest.write_text(json.dumps(packet))
                p = subprocess.run(args, check=False, capture_output=True, text=True)
                self.assertEqual(p.returncode, code, p.stderr)
                self.assertIn("decision", json.loads(p.stdout))
