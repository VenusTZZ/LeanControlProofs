"""Loopback-only development API and single-job verifier for trusted tasks."""

import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

from prepare_task import RESEARCH, ROOT, prepare


def digest(data):
    return hashlib.sha256(data).hexdigest()


def catalog():
    # Serve the exact export checked by Task 02. Never publish the task directory.
    tasks = {}
    for directory in sorted((RESEARCH / "tasks").glob("*/v*/task.json")):
        with TemporaryDirectory() as temp:
            out = Path(temp) / "solver"
            prepare(directory.parent, out)
            files = {p.relative_to(out).as_posix(): p.read_bytes().decode()
                     for p in out.rglob("*") if p.is_file()}
        card = json.loads(files["task.json"])
        tasks[card["id"], card["version"]] = {
            "task": card,
            "inputs_sha256": digest(files["inputs.sha256"].encode()),
            "files": files,
        }
    return tasks


def lookup(db, key):
    row = db.execute("SELECT * FROM jobs WHERE id = ?", (key,)).fetchone()
    if row is None:
        return None
    result = {
        "submission_id": key, "task": row["task"], "version": row["version"],
        "inputs_sha256": row["inputs"], "submission_sha256": digest(row["source"]),
        "status": "queued",
    }
    if row["receipt"]:
        result["receipt"] = json.loads(row["receipt"])
        result["status"] = result["receipt"]["status"]
    return result


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def send(self, code, body, mime="application/json"):
        if mime == "application/json":
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def authorized(self):
        auth = self.headers.get("Authorization", "")
        if secrets.compare_digest(auth.encode(), b"Bearer " + self.server.token):
            return True
        self.send(401, {"error": "authorization_required"})
        return False

    def do_GET(self):
        if self.path == "/get-started.md":
            return self.send(200, (ROOT / "get-started.md").read_bytes(), "text/markdown")
        if self.path == "/lcp.py":
            return self.send(200, (ROOT / "scripts/lcp.py").read_bytes(), "text/plain")
        if self.path == "/openapi.json":
            return self.send(200, json.loads((ROOT / "protocol/openapi.json").read_bytes()))
        if self.path == "/api/v1/tasks":
            return self.send(200, [{k: v for k, v in t.items() if k != "files"}
                                   for t in self.server.tasks.values()])
        match = re.fullmatch(r"/api/v1/tasks/([A-Z0-9-]+)/versions/([0-9]{1,9})/bundle", self.path)
        if match:
            task = self.server.tasks.get((match[1], int(match[2])))
            if task:
                return self.send(200, task)
        match = re.fullmatch(r"/api/v1/submissions/([a-f0-9]{64})", self.path)
        if match:
            if not self.authorized():
                return
            result = lookup(self.server.db, match[1])
            if result:
                return self.send(200, result)
        self.send(404, {"error": "not_found"})

    def do_POST(self):
        if self.path != "/api/v1/submissions":
            return self.send(404, {"error": "not_found"})
        if not self.authorized():
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 1_048_576:
                return self.send(413, {"error": "invalid_size"})
            data = json.loads(self.rfile.read(length))
            task, version = data["task"], data["version"]
            if not isinstance(task, str) or type(version) is not int or not isinstance(data["source"], str):
                raise ValueError
            source = data["source"].encode()
            bundle = self.server.tasks.get((task, version))
            if not bundle or data["inputs_sha256"] != bundle["inputs_sha256"]:
                return self.send(409, {"error": "task_version_conflict"})
        except (ValueError, TypeError, KeyError):
            return self.send(400, {"error": "invalid_submission"})

        inputs = bundle["inputs_sha256"]
        key = digest(bytes.fromhex(inputs) + source)
        db = self.server.db
        with db:
            cursor = db.execute("INSERT OR IGNORE INTO jobs VALUES (?, ?, ?, ?, ?, NULL)",
                                (key, task, version, inputs, source))
        self.send(202 if cursor.rowcount else 200, lookup(db, key))


def verify(db, key, trusted_source):
    # A single operator starts one job. An interrupted check leaves the row queued.
    row = db.execute("SELECT * FROM jobs WHERE id = ?", (key,)).fetchone()
    if not row:
        raise SystemExit("Unknown submission")
    if row["receipt"] and json.loads(row["receipt"])["status"] != "environment_error":
        return lookup(db, key)
    bundle = catalog().get((row["task"], row["version"]))
    if not bundle or bundle["inputs_sha256"] != row["inputs"]:
        raise SystemExit("Task inputs changed since submission")
    with TemporaryDirectory() as temp:
        path = Path(temp) / "Solution.lean"
        path.write_bytes(row["source"])
        command = [sys.executable, str(ROOT / "scripts/check_submission.py"),
                   row["task"], str(row["version"]), str(path)]
        if trusted_source:
            # Only the operator can approve the exact bytes for an unsandboxed run.
            if trusted_source.read_bytes() != row["source"]:
                raise SystemExit("Source differs from the trusted local file")
            command.append("--trusted-local")
        result = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE)
    receipt = json.loads(result.stdout)
    status = {"accepted": 0, "rejected": 1, "environment_error": 2}
    if (result.returncode != status[receipt["status"]]
            or receipt.get("inputs_sha256") != row["inputs"]
            or receipt.get("submission_sha256") != digest(row["source"])):
        raise SystemExit("Checker did not return a matching receipt")
    with db:
        db.execute("UPDATE jobs SET receipt = ? WHERE id = ?", (json.dumps(receipt), key))
    return lookup(db, key)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve")
    serve.add_argument("--port", type=int, default=8765)
    worker = commands.add_parser("verify")
    worker.add_argument("submission_id")
    worker.add_argument("--trusted-source", type=Path, help="disable sandbox only for this reviewed file")
    args = parser.parse_args()
    os.umask(0o077)
    args.state.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(args.state / "queue.sqlite3")
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, task TEXT, version INTEGER, "
               "inputs TEXT, source BLOB, receipt TEXT)")
    if args.command == "verify":
        print(json.dumps(verify(db, args.submission_id, args.trusted_source)))
        return
    token = args.state / "token"
    if not token.exists():
        token.write_text(secrets.token_urlsafe(32))
    with HTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.tasks = catalog()
        server.db = db
        server.token = token.read_bytes().strip()
        if not server.token:
            raise SystemExit("Empty service token")
        client_hash = digest((ROOT / "scripts/lcp.py").read_bytes())
        print(json.dumps({"port": server.server_port, "client_sha256": client_hash}), flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
