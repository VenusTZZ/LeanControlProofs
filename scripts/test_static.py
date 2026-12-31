"""Exercise the Pages bundle and the Git input boundary without cloud credentials."""

from functools import partial
from http.server import HTTPServer, SimpleHTTPRequestHandler
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

import leaderboard

from build_site import build
from check_proof_pr import extract
from prepare_task import RESEARCH


class StaticPilot(unittest.TestCase):
    def test_merged_proof_board(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            build(out)
            boards = json.loads((out / "api/v1/leaderboards.json").read_text())
            for board in boards:
                key = f"{board['task']}/v{board['version']}"
                page = (out / "problems" / key / "index.html").read_text()
                self.assertIn('id="leaderboard"', page)
                for entry in board["merged"]:
                    self.assertTrue(entry["path"].startswith(f"proofs/{key}/"))
                    self.assertIn(f"/pull/{entry['number']}", page)
            demo = next(b for b in boards if b["task"] == "DEMO-LYAP-001" and b["version"] == 1)
            self.assertEqual(demo["merged"][0]["number"], 1)
            for path, artwork in (("index.html", "phase.webp"), ("review/index.html", "review.webp")):
                html = (out / path).read_text()
                self.assertIn(f'src="/{artwork}"', html)
                self.assertTrue((out / artwork).is_file())
            for asset in ("heading.woff2", "OFL.txt", "paper.mjs", "extract.js", "pdf.min.mjs",
                          "pdf.worker.min.mjs", "pdfjs-LICENSE.txt", "standard_fonts/FoxitSerif.pfb",
                          "cmaps/LICENSE"):
                self.assertTrue((out / asset).is_file())
            self.assertTrue((out / "matrix.mjs").is_file())

    def test_proof_ranking_excludes_unmerged_or_unrelated_changes(self):
        with TemporaryDirectory() as tmp, patch.object(leaderboard, "ROOT", Path(tmp)):
            folder = Path(tmp) / "proofs/TEST-001/v1"
            folder.mkdir(parents=True)
            for name in ("one", "two", "unresolved"):
                (folder / f"{name}.lean").touch()

            def pr(number, date):
                return dict(number=number, merged_at=date, title="Solution",
                            base={"ref": "master"}, user={"login": "example"})

            with patch.object(leaderboard, "github", side_effect=[
                [{"sha": "abc"}], [pr(7, None), pr(8, "2026-03-01"), pr(9, "2026-04-01")],
                [{"filename": "research/README.md", "status": "modified"}],
                [{"filename": "proofs/TEST-001/v1/one.lean", "status": "added"}],
                [{"sha": "def"}], [pr(10, "2026-01-01")],
                [{"filename": "proofs/TEST-001/v1/two.lean", "status": "added"}],
                TimeoutError("offline"),
            ]):
                merged, pending = leaderboard.leaderboard("TEST-001", 1, {})
            self.assertEqual([p["number"] for p in merged], [10, 9])
            self.assertEqual(pending, ["proofs/TEST-001/v1/unresolved.lean"])

    def test_download_and_read_only_client(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "site"
            out.mkdir()
            build(out)
            self.assertFalse(list(out.rglob("*reference*")))
            handler = partial(SimpleHTTPRequestHandler, directory=out)
            with HTTPServer(("127.0.0.1", 0), handler) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    env = dict(os.environ, LCP_SITE=f"http://127.0.0.1:{server.server_port}")
                    client = [sys.executable, "-I", str(out / "lcp.py")]
                    listing = subprocess.run(client + ["task", "list"], env=env, cwd=root,
                                             check=True, capture_output=True)
                    cards = [entry["task"] for entry in json.loads(listing.stdout)]
                    expected = [json.loads(p.read_text()) for p in (RESEARCH / "tasks").glob("*/v*/task.json")]
                    self.assertCountEqual(cards, expected)
                    area = "fully-actuated-systems"
                    self.assertIn(f'id="{area}"', (out / "index.html").read_text())
                    subset = subprocess.run(client + ["task", "list", "--area", area], env=env,
                                            cwd=root, check=True, capture_output=True)
                    self.assertCountEqual([e["task"] for e in json.loads(subset.stdout)],
                                          [card for card in cards if card["problem"] == area])
                    for card in cards:
                        task, version = card["id"], str(card["version"])
                        with self.subTest(task=task, version=version):
                            key = Path(task) / f"v{version}"
                            folder = f"{task}-v{version}"
                            self.assertTrue((out / "problems" / key / "index.html").is_file())
                            command = client + ["task", "checkout", task, "--version", version, "--out", folder]
                            subprocess.run(command, env=env, cwd=root, check=True, capture_output=True)
                            lock = RESEARCH / "tasks" / key / "inputs.sha256"
                            self.assertEqual((root / folder / "inputs.sha256").read_bytes(), lock.read_bytes())
                    solver = root / "DEMO-LYAP-001-v1"
                    result = subprocess.run(client + ["submit"], cwd=solver, env=env, capture_output=True)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("static_site_read_only", json.loads(result.stdout)["diagnostic"])
                    # These failures must precede Lake execution, including on CI without Lean.
                    def expect_error(name, prior, diagnostic):
                        command = client + ["pr", "prepare", name, "--out", "../review",
                                            "--idea", "demo", "--prior-work", prior,
                                            "--libraries", "Mathlib", "--ai", "None"]
                        result = subprocess.run(command, cwd=solver, env=env, capture_output=True)
                        self.assertEqual(result.returncode, 2)
                        self.assertEqual(json.loads(result.stdout)["diagnostic"], diagnostic)
                        self.assertFalse((root / "review").exists())

                    expect_error("../escape", "None", "invalid_proof_name")
                    expect_error("demo", "  ", "incomplete_disclosure")
                    solution = solver / "Solution.lean"
                    solution.write_text("example : True := by trivial\n")
                    expect_error("demo", "None", "header_mismatch")
                    index = out / "api/v1/tasks/DEMO-LYAP-001/versions/1/bundle.json"
                    bundle = json.loads(index.read_text())
                    bundle["files"]["Solution.lean"] = "modified"
                    index.write_text(json.dumps(bundle))
                    expect_error("demo", "None", "bundle_mismatch")
                    result = subprocess.run(client + ["task", "checkout", "DEMO-LYAP-001", "--out", "bad"],
                                            env=env, cwd=root, capture_output=True)
                    self.assertEqual(json.loads(result.stdout)["diagnostic"], "bundle_mismatch")
                    self.assertFalse((root / "bad").exists())
                finally:
                    server.shutdown()
                    thread.join()

    @unittest.skipUnless(os.environ.get("LCP_TEST_SITE"), "set LCP_TEST_SITE to test a deployed site")
    def test_public_checkout(self):
        # Loopback tests cannot detect HTTPS proxy or edge request filtering failures.
        env = dict(os.environ, LCP_SITE=os.environ["LCP_TEST_SITE"])
        client = Path(__file__).resolve().with_name("lcp.py")
        with TemporaryDirectory() as tmp:
            result = subprocess.run(
                [sys.executable, "-I", str(client), "task", "checkout", "DEMO-LYAP-001", "--version", "1"],
                cwd=tmp, env=env, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            downloaded = Path(tmp) / "DEMO-LYAP-001/inputs.sha256"
            expected = RESEARCH / "tasks/DEMO-LYAP-001/v1/inputs.sha256"
            self.assertEqual(downloaded.read_bytes(), expected.read_bytes())

    def test_only_one_new_proof(self):
        with TemporaryDirectory() as tmp:
            previous = Path.cwd()
            try:
                os.chdir(tmp)
                subprocess.run(["git", "init", "-q"], check=True)
                base = subprocess.check_output(["git", "write-tree"]).strip()
                proof = Path("proofs/DEMO-LYAP-001/v1/example.lean")
                proof.parent.mkdir(parents=True)
                proof.write_bytes(b"example")
                subprocess.run(["git", "add", "proofs"], check=True)
                added = subprocess.check_output(["git", "write-tree"]).strip()
                self.assertEqual(extract(base, added), ("DEMO-LYAP-001", "1", b"example"))
                proof.write_bytes(b"replacement")
                subprocess.run(["git", "add", "proofs"], check=True)
                edited = subprocess.check_output(["git", "write-tree"]).strip()
                with self.assertRaises(ValueError):
                    extract(added, edited)
                Path("lakefile.toml").touch()
                subprocess.run(["git", "add", "lakefile.toml"], check=True)
                mixed = subprocess.check_output(["git", "write-tree"]).strip()
                with self.assertRaises(ValueError):
                    extract(base, mixed)
            finally:
                os.chdir(previous)


if __name__ == "__main__":
    unittest.main()
