"""Replay the loopback pilot with a separate client directory and trusted fixtures."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from urllib.request import urlopen

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[1]
TASK = ROOT / "research/tasks/DEMO-LYAP-001/v1"


class Pilot(unittest.TestCase):
    def test_round_trip(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        state = base / "private"
        server = [sys.executable, str(ROOT / "scripts/lcp_service.py"), "--state", str(state)]
        client = base / "lcp.py"
        env = dict(os.environ, LCP_TOKEN_FILE=str(state / "token"))

        env.pop("LCP_SITE", None)

        def start():
            process = subprocess.Popen(server + ["serve", "--port", "0"], cwd=base,
                                       stdout=subprocess.PIPE, text=True)
            self.addCleanup(stop, process)
            info = json.loads(process.stdout.readline())
            env["LCP_PORT"] = str(info["port"])
            with urlopen(f"http://127.0.0.1:{info['port']}/lcp.py", timeout=10) as download:
                source = download.read()
            self.assertEqual(hashlib.sha256(source).hexdigest(), info["client_sha256"])
            client.write_bytes(source)
            return process

        def stop(process):
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)
            process.stdout.close()

        def cli(*args, code=0, cwd=base):
            result = subprocess.run([sys.executable, "-I", str(client), *args], cwd=cwd,
                                    env=env, text=True, capture_output=True)
            self.assertEqual(result.returncode, code, result.stderr + result.stdout)
            return json.loads(result.stdout)

        service = start()
        with urlopen(f"http://127.0.0.1:{env['LCP_PORT']}/get-started.md", timeout=10) as guide:
            self.assertEqual(guide.read(), (ROOT / "get-started.md").read_bytes())
        with urlopen(f"http://127.0.0.1:{env['LCP_PORT']}/openapi.json", timeout=10) as response:
            spec = json.load(response)

        def validate(name, data):
            schema = {"components": spec["components"], "$ref": f"#/components/schemas/{name}"}
            Draft202012Validator(schema).validate(data)

        self.assertEqual(cli("doctor")["status"], "ready")
        entry = cli("task", "list", "--area", "discrete-stability")[0]
        validate("Entry", entry)
        task = entry["task"]["id"]
        self.assertEqual(cli("task", "show", task, "--version", "1"), entry)
        cli("task", "checkout", task)
        out = base / task
        self.assertFalse(list(out.rglob("*reference*")))
        solution = out / "Solution.lean"
        template = solution.read_text()
        # Only reuse third-party caches. The client has no platform modules on sys.path.
        (out / ".lake").mkdir()
        (out / ".lake/packages").symlink_to(ROOT / ".lake/packages", target_is_directory=True)
        first = cli("check", code=1, cwd=out)
        self.assertIn("Tactic.unsolvedGoals", [m["kind"] for m in first["diagnostics"]])
        package = base / "contribution"
        prepare = ["pr", "prepare", "example", "--out", str(package), "--idea", "Energy bound",
                   "--prior-work", "Repository fixture", "--libraries", "Mathlib v4.36.0", "--ai", "None"]
        self.assertEqual(cli(*prepare, code=1, cwd=out)["status"], "failed")
        self.assertFalse(package.exists())
        trusted = base / "reviewed.lean"
        trusted.write_text(template.removesuffix("  skip\n") + (TASK / "reference.lean.in").read_text())
        solution.write_bytes(trusted.read_bytes())
        cli("task", "checkout", task, code=2)
        self.assertEqual(cli("check", cwd=out)["status"], "passed")

        prepared = cli(*prepare, cwd=out)
        self.assertEqual(prepared["status"], "prepared")
        self.assertEqual(prepared["proof"], f"proofs/{task}/v1/example.lean")
        self.assertEqual((package / prepared["proof"]).read_bytes(), trusted.read_bytes())
        draft = (package / prepared["draft"]).read_text()
        for item in ("Energy bound", "Repository fixture", "Mathlib v4.36.0", "None",
                     entry["inputs_sha256"], hashlib.sha256(trusted.read_bytes()).hexdigest()):
            self.assertIn(item, draft)
        self.assertEqual(cli(*prepare, cwd=out, code=2)["diagnostic"], "output_exists")

        token = env["LCP_TOKEN_FILE"]
        invalid = base / "invalid"
        invalid.write_text("wrong-token")
        env["LCP_TOKEN_FILE"] = str(invalid)
        self.assertEqual(cli("submit", cwd=out, code=2)["diagnostic"], "authorization_required")
        env["LCP_TOKEN_FILE"] = token
        lock = out / "inputs.sha256"
        original = lock.read_bytes()
        lock.write_bytes(original.rstrip())
        self.assertEqual(cli("submit", cwd=out, code=2)["diagnostic"], "task_version_conflict")
        lock.write_bytes(original)
        queued = cli("submit", cwd=out)
        validate("Job", queued)
        self.assertEqual(queued["status"], "queued")
        self.assertEqual(cli("submit", cwd=out), queued)
        key = queued["submission_id"]
        stop(service)
        start()
        self.assertEqual(cli("submission", "show", key), queued)
        verify = server + ["verify", key, "--trusted-source"]
        mismatch = subprocess.run(verify + [str(client)], text=True, capture_output=True)
        self.assertNotEqual(mismatch.returncode, 0)
        self.assertEqual(cli("submission", "show", key), queued)
        subprocess.run(verify + [str(trusted)], check=True, stdout=subprocess.PIPE)
        result = cli("submission", "show", key)
        validate("Job", result)
        self.assertEqual(result["status"], "accepted", result)
        self.assertEqual(result["receipt"]["mode"], "trusted_local")
        self.assertEqual(result["receipt"]["inputs_sha256"], entry["inputs_sha256"])
        self.assertEqual(result["receipt"]["submission_sha256"], queued["submission_sha256"])

        solution.write_text("import LeanControlProofs\n" + trusted.read_text())
        other = cli("submit", cwd=out)["submission_id"]
        subprocess.run(server + ["verify", other], check=True, stdout=subprocess.PIPE)
        rejected = cli("submission", "show", other, code=1)
        validate("Job", rejected)
        self.assertEqual(rejected["receipt"]["reason"], "header_mismatch")


if __name__ == "__main__":
    unittest.main()
