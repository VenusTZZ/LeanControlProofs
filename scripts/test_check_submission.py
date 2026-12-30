"""Run trusted DEMO-LYAP-001 fixtures and emit one JSON receipt per case on stdout."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from prepare_task import RESEARCH, ROOT, prepare


TASK = RESEARCH / "tasks/DEMO-LYAP-001/v1"


def examples(template):
    header, theorem = template.split("public theorem ")
    declaration, goal = theorem.split(" :\n    ")
    goal = goal.removesuffix(" := by\n  skip\n")
    start = header + "public theorem " + declaration + " :\n    "
    valid = template.removesuffix("  skip\n") + (TASK / "reference.lean.in").read_text()
    yield "reference", valid, 0, "verified"
    yield "weaker", start + "True := by trivial\n", 1, "statement_mismatch"
    extra = start + f"False → ({goal}) := by\n  intro h\n  contradiction\n"
    yield "extra_assumption", extra, 1, "statement_mismatch"
    for case, helper in [
        ("indirect_placeholder", f"theorem helper : {goal} := by sorry"),
        ("extra_axiom", f"axiom helper : {goal}"),
    ]:
        source = header + helper + "\n\npublic theorem " + declaration + f" : {goal} := helper\n"
        yield case, source, 1, "forbidden_axiom"
    yield "unsolved", template, 1, "proof_error"
    yield "renamed", valid.replace(declaration, "another_result"), 1, "missing_theorem"
    yield "axiom_as_target", header + f"public axiom {declaration} : {goal}\n", 1, "wrong_declaration"
    yield "extra_import", "import LeanControlProofs\n" + valid, 1, "header_mismatch"
    yield "missing_dependencies", valid, 2, "missing_dependencies"


class SubmissionChecks(unittest.TestCase):
    def test_receipts(self):
        with TemporaryDirectory() as temp:
            workspace = Path(temp) / "solver"
            prepare(TASK, workspace)
            template = (workspace / "Solution.lean").read_text()
            cases = list(examples(template))

            def run(case):
                label, source, _, _ = case
                path = workspace / f"{label}.lean"
                path.write_text(source)
                # Use a clean copy of the checker without the prebuilt package directory.
                root = ROOT
                if label == "missing_dependencies":
                    root = Path(temp) / "empty"
                    prepare(TASK, root)
                    (root / "scripts").mkdir()
                    for script in ("check_submission.py", "prepare_task.py"):
                        shutil.copyfile(ROOT / "scripts" / script, root / "scripts" / script)
                    shutil.copytree(TASK, root / TASK.relative_to(ROOT))
                    shutil.copyfile(RESEARCH / "task.schema.json", root / "research/task.schema.json")
                return subprocess.run(
                    [sys.executable, "scripts/check_submission.py", "DEMO-LYAP-001", "1",
                     str(path), "--trusted-local"],
                    cwd=root, text=True, capture_output=True,
                )

            with ThreadPoolExecutor(max_workers=3) as pool:
                for case, result in zip(cases, pool.map(run, cases)):
                    label, source, code, reason = case
                    with self.subTest(case=label):
                        self.assertTrue(result.stdout, result.stderr)
                        receipt = json.loads(result.stdout)
                        print(json.dumps(dict(case=label, **receipt), ensure_ascii=False), flush=True)
                        self.assertEqual(result.returncode, code, receipt)
                        self.assertEqual(receipt["mode"], "trusted_local")
                        self.assertEqual(receipt["status"], ("accepted", "rejected", "environment_error")[code])
                        self.assertEqual(receipt["reason"], reason, receipt)
                        self.assertEqual(receipt["submission_sha256"], hashlib.sha256(source.encode()).hexdigest())
                        if label == "indirect_placeholder":
                            self.assertIn("sorryAx", receipt["diagnostic"])


if __name__ == "__main__":
    unittest.main()
