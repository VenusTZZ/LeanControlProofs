"""Integration checks for public development tasks. Run after lake build."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from prepare_task import ROOT, RESEARCH, prepare


TASK = RESEARCH / "tasks" / "DEMO-LYAP-001" / "v1"


class TaskWorkspace(unittest.TestCase):
    def test_export_preserves_existing_work(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "solver"
            prepare(TASK, out)
            (out / "Solution.lean").write_text("work in progress")
            with self.assertRaises(FileExistsError):
                prepare(TASK, out)
            self.assertEqual((out / "Solution.lean").read_text(), "work in progress")

    def test_edited_inputs_are_rejected_before_export(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            for name in (
                "scripts/prepare_task.py",
                "lean-toolchain",
                "lakefile.toml",
                "lake-manifest.json",
                "LeanControlProofs/FeedbackModel.lean",
                "research/task.schema.json",
            ):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, root / name)
            task_dir = root / TASK.relative_to(ROOT)
            shutil.copytree(TASK, task_dir)

            def reject(task, reason):
                (task_dir / "task.json").write_text(json.dumps(task))
                result = subprocess.run(
                    [
                        sys.executable,
                        "scripts/prepare_task.py",
                        "DEMO-LYAP-001",
                        "1",
                        "--out",
                        "../solver",
                    ],
                    cwd=root,
                    text=True,
                    capture_output=True,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(reason, result.stderr)
                self.assertFalse((Path(tmp) / "solver").exists())

            original = (TASK / "task.json").read_text()
            weaker = json.loads(original)
            weaker["lean"]["type"] = "True"
            reject(weaker, "inputs.sha256")
            unapproved = json.loads(original)
            unapproved["lean"]["permitted_axioms"].append("sorryAx")
            reject(unapproved, "permitted_axioms")

    def test_model_and_proof_are_separate(self):
        for card in sorted((RESEARCH / "tasks").glob("*/v*/task.json")):
            with self.subTest(task=card.parent.relative_to(RESEARCH)):
                self.check_export(card.parent)

    def check_export(self, task):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "solver"
            prepare(task, out)
            self.assertEqual(
                {str(p.relative_to(out)) for p in out.rglob("*") if p.is_file()},
                {
                    "lean-toolchain",
                    "lakefile.toml",
                    "lake-manifest.json",
                    "task.json",
                    "LeanControlProofs/FeedbackModel.lean",
                    "Solution.lean",
                    "inputs.sha256",
                },
            )
            # Reuse only third-party packages. Never inherit the repository's LEAN_PATH.
            env = os.environ.copy()
            env.pop("LEAN_PATH", None)
            (out / ".lake").mkdir()
            (out / ".lake/packages").symlink_to(ROOT / ".lake/packages", target_is_directory=True)

            def lake(*args):
                result = subprocess.run(
                    ["lake", *args],
                    cwd=out,
                    env=env,
                    text=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                )
                self.assertEqual(result.returncode, 0, result.stdout)
                return result.stdout

            lake("build", "--wfail", "LeanControlProofs.FeedbackModel")
            env["LEAN_PATH"] = lake("env", "printenv", "LEAN_PATH").strip()

            def compile_lean(path):
                return subprocess.run(
                    ["lean", "-DwarningAsError=true", path],
                    cwd=out,
                    env=env,
                    text=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                )

            template = (out / "Solution.lean").read_text()
            incomplete = compile_lean("Solution.lean")
            self.assertNotEqual(incomplete.returncode, 0)
            self.assertIn("unsolved goals", incomplete.stdout)

            for module in (
                "LeanControlProofs",
                "LeanControlProofs.StateFeedback",
                "LeanControlProofs.ControlLibFeedback",
            ):
                with self.subTest(module=module):
                    (out / "Probe.lean").write_text(f"import {module}\n")
                    probe = compile_lean("Probe.lean")
                    self.assertNotEqual(probe.returncode, 0)
                    self.assertIn(module, probe.stdout)

            # Only now introduce the trusted answer, as a proof body under the same statement.
            proof = (task / "reference.lean.in").read_text()
            lean = json.loads((out / "task.json").read_text())["lean"]
            name = f"{lean['namespace']}.{lean['theorem']}"
            source = template.removesuffix("  skip\n") + proof + f"\n#print axioms {name}\n"
            (out / "Reference.lean").write_text(source)
            reference = compile_lean("Reference.lean")
            self.assertEqual(reference.returncode, 0, reference.stdout)
            report = re.search(
                rf"'{re.escape(name)}' depends on axioms:\s*\[([^\]]+)\]", reference.stdout
            )
            self.assertIsNotNone(report, reference.stdout)
            used = {item.strip() for item in report.group(1).split(",")}
            self.assertLessEqual(used, set(lean["permitted_axioms"]))


if __name__ == "__main__":
    unittest.main()
