"""Offline SOP-11 regression tests. Use isolated projects and synthetic observations."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "bin/keel"
PDF = b"%PDF-1.4\n% synthetic preflight fixture\n%%EOF\n"
NOTES = ("--integrity", "viewer and totals", "--visual", "all pages",
         "--accessibility", "reading order", "--privacy", "metadata checked")


class QualityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="keel project ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.name = "final report.PDF"
        self.file = self.root / self.name
        self.file.write_bytes(PDF)

    def cli(self, *args, status=0, cli=CLI):
        env = dict(os.environ, KEEL_PROJECT=str(self.root), KEEL_HOME=str(cli.parents[1]))
        env["PATH"] = str(self.root / ".tools") + os.pathsep + env["PATH"]
        result = subprocess.run(["bash", str(cli), *args], cwd=self.root, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.assertEqual(result.returncode, status, result.stdout)
        self.assertNotIn("Traceback", result.stdout)
        return result.stdout

    def record(self, name=None, **kwargs):
        return self.cli("quality", "--record", name or self.name, *NOTES, **kwargs)

    def test_select_only_relevant_profiles(self):
        out = self.cli("quality", self.name, "new.docx", "--profile", "research")
        self.assertEqual([s for s in out.splitlines() if s.startswith("# ")],
                         ["# Universal", "# Documents", "# Research"])
        out = self.cli("quality", "a.tsx", "s.sql", "Dockerfile", "a.pptx", "b.xlsx", "c.mp4")
        for title in ("Frontend", "Backend", "Infrastructure", "Presentations", "Spreadsheets", "Multimedia"):
            self.assertIn("# " + title, out)
        self.cli("quality", "--profile", "unknown", status=2)

    def test_standalone_pdf_and_stale_record(self):
        self.assertIn("inspection missing", self.cli("verify", "all", status=1))
        self.cli("quality", "--record", self.name, "--visual", " ", status=2)
        self.record()
        self.assertIn("VERIFY: PASS", self.cli("verify"))
        self.file.write_bytes(PDF.replace(b"1.4", b"1.5"))
        self.assertIn("file changed", self.cli("verify", "quality", self.name, status=1))
        self.record()
        self.cli("verify", "quality", self.name)

    def test_missing_empty_and_damaged(self):
        self.cli("verify", "quality", status=1)
        self.cli("verify", "typo", status=2)
        self.cli("verify", "quality", "missing.pdf", status=1)
        for data in (b"", b"bad", b"%PDF-1.7\ntruncated"):
            self.file.write_bytes(data)
            self.record(status=1)
        (self.root / "bad.docx").write_bytes(b"bad")
        self.record("bad.docx", status=1)

    def test_incomplete_json(self):
        self.record()
        record = next((self.root / "logs/agent/quality").glob("*.json"))
        data = json.loads(record.read_text())
        data["evidence"]["privacy"] = ""
        record.write_text(json.dumps(data))
        self.cli("verify", "quality", self.name, status=1)
        record.write_text("{")
        self.cli("verify", "quality", self.name, status=1)

    def test_office_preflight(self):
        for name, part, body in (
            ("test.docx", "word/document.xml", "<document><body/></document>"),
            ("test.pptx", "ppt/presentation.xml", "<presentation><sldId/></presentation>"),
            ("test.xlsx", "xl/workbook.xml", "<workbook><sheet/></workbook>"),
        ):
            for xml in (None, "<broken", "<other/>", body):
                with zipfile.ZipFile(self.root / name, "w") as archive:
                    archive.writestr("[Content_Types].xml", "<Types/>")
                    archive.writestr("_rels/.rels", "<Relationships/>")
                    if xml:
                        archive.writestr(part, xml)
                self.record(name, status=0 if xml == body else 1)
        self.cli("verify", "quality", "test.docx", "test.pptx", "test.xlsx")
        self.cli("verify", "quality", "test.xlsx", self.name, status=1)

    def test_plan_contracts_in_mixed_project(self):
        (self.root / "requirements.txt").write_text("")
        (self.root / "PLAN.md").write_text(
            "| 1 | file | 🔄 | — | user review | |\n"
            "| 2 | future | ⬜ | — | user review | |\n"
            "| 3 | ~~old~~ | — | — | — | |\n"
            "## Contracts\n"
            f"- Task 1 — OUT: `{self.name}` — shape: report\n"
            "- Task 2 — OUT: `future.pdf` — shape: future\n")
        # Keep the mixed-project test independent of installed Python tools.
        tools = self.root / ".tools"
        tools.mkdir()
        for name in ("ruff", "mypy", "pytest"):
            tool = tools / name
            tool.write_text("#!/bin/sh\nexit 0\n")
            tool.chmod(0o755)
        (self.root / "input.pdf").write_bytes(b"source")
        self.assertIn("inspection missing", self.cli("verify", "all", status=1))
        self.record()
        self.cli("verify", "all")
        plan = self.root / "PLAN.md"
        plan.write_text(plan.read_text().replace("🔄", "✅"))
        self.file.unlink()
        self.assertIn("missing or empty", self.cli("verify", "all", status=1))

    def test_checker_prompt_and_veto(self):
        self.cli("check", "--prompt", "1", self.name)
        prompt = (self.root / "logs/agent/checker_task1.prompt.md").read_text()
        self.assertIn("# Documents", prompt)
        self.assertIn("check_quality", prompt)
        answer = {"check_" + key: {"result": "PASS", "note": "tested"}
                  for key in ("accurate", "current", "references")}
        answer.update(verdict="KEEP", rationale="checked")
        def check(status):
            (self.root / "verdict.json").write_text(json.dumps(answer))
            out = self.cli("check", "--from", "1", "verdict.json", self.name, status=status)
            self.assertIn("CHECKER: DROP" if status else "CHECKER: KEEP", out)
        answer["check_quality"] = {"result": "PASS", "note": "all pages"}
        check(1)  # unseen file
        self.record()
        check(0)
        answer["check_quality"]["result"] = "FAIL"
        check(1)
        answer["check_quality"] = {"result": "PASS", "note": " "}
        check(1)
        del answer["check_quality"]
        check(1)
        self.file.write_bytes(PDF + b"\n")
        self.cli("check", "--record", "1", "KEEP", "tested", self.name, status=1)

    def test_copy_in(self):
        for folder in ("scripts", "bin", "docs/quality"):
            shutil.copytree(ROOT / folder, self.root / folder)
        cli = self.root / "bin/keel"
        self.assertIn("# Documents", self.cli("quality", self.name, cli=cli))
        self.record(cli=cli)
        self.cli("verify", "quality", self.name, cli=cli)

    def test_subagent_matches_role_and_schema(self):
        prompt = (ROOT / "prompts/checker.md").read_text()
        self.assertTrue((ROOT / "agents/checker.md").read_text().endswith(prompt))
        schema = json.loads((ROOT / "prompts/checker.schema.json").read_text())
        self.assertIn("check_quality", schema["required"])
        example = json.loads(prompt.rsplit("```json", 1)[1].split("```")[0])
        self.assertEqual(set(example), set(schema["required"]))


if __name__ == "__main__":
    unittest.main()
