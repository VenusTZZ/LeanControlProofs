#!/usr/bin/env python3
"""LeanControlProofs v1 client. Python 3.10+, JSON output, static site or loopback pilot."""

import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def api(path, data=None, private=False):
    site = os.environ.get("LCP_SITE")
    if site:
        if private or data is not None:
            raise ValueError("static_site_read_only: contribute via GitHub PR")
        url = urlsplit(site)
        if url.scheme == "https" and url.hostname:
            # Public downloads should honor HTTPS_PROXY and NO_PROXY like curl.
            request = Request(f"https://{url.netloc}/api/v1/{path}.json",
                              headers={"User-Agent": "LeanControlProofs/1.0"})
            with urlopen(request, timeout=30) as response:
                return json.load(response)
        if url.scheme != "http" or url.hostname != "127.0.0.1":
            raise ValueError("use an HTTPS site or local preview")
        port = url.port or 80
        path += ".json"
    else:
        port = int(os.environ.get("LCP_PORT", "8765"))
    headers = {}
    if private:
        token = Path(os.environ["LCP_TOKEN_FILE"]).read_text().strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]+", token):
            raise ValueError("invalid_token_file")
        headers["Authorization"] = "Bearer " + token
    body = None
    if data is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(data, ensure_ascii=False).encode()
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    try:
        conn.request("GET" if body is None else "POST", "/api/v1/" + path, body, headers)
        response = conn.getresponse()
        result = json.loads(response.read())
        if response.status >= 400:
            raise ValueError(result["error"])
        return result
    finally:
        conn.close()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checkout(entry, out):
    card = entry["task"]
    bundle = api(f"tasks/{card['id']}/versions/{card['version']}/bundle")
    files = {k: v.encode() for k, v in bundle["files"].items()}
    lock = files.pop("inputs.sha256")
    expected = "".join(f"{digest(data)}  {name}\n" for name, data in sorted(files.items()))
    if (digest(lock) != entry["inputs_sha256"] or lock != expected.encode()
            or json.loads(files["task.json"]) != card):
        raise ValueError("bundle_mismatch")
    for name in files:
        if name in {"lean-toolchain", "lakefile.toml", "lake-manifest.json", "task.json", "Solution.lean"}:
            continue
        if not re.fullmatch(r"LeanControlProofs/(?:[A-Za-z0-9_]+/)*[A-Za-z0-9_]+\.lean", name):
            raise ValueError("invalid_bundle_path")
    out.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        path = out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    (out / "inputs.sha256").write_bytes(lock)
    return {"workspace": str(out.resolve()), "task": card["id"], "version": card["version"]}


def workspace():
    lock = Path("inputs.sha256").read_bytes()
    for line in lock.decode().splitlines():
        checksum, name = line.split("  ", 1)
        if name != "Solution.lean" and digest(Path(name).read_bytes()) != checksum:
            raise ValueError("modified_input: " + name)
    return json.loads(Path("task.json").read_bytes()), digest(lock)


def lake(*args):
    env = os.environ.copy()
    for key in ("LEAN_PATH", "LEAN_SRC_PATH", "ELAN_TOOLCHAIN", "LCP_TOKEN_FILE"):
        env.pop(key, None)
    return subprocess.run(["lake", *args], env=env, capture_output=True, text=True)


def check(card, fetch_cache):
    imports = card["lean"]["imports"]
    if fetch_cache:
        targets = [m for m in imports if m.startswith("Mathlib.")]
        cache = lake("exe", "cache", "get", "Mathlib.Basic.Real.Basic", *targets)
        if cache.returncode:
            raise ValueError((cache.stdout + cache.stderr)[-2000:])
    built = lake("build", "--wfail", *(m for m in imports if m.startswith("LeanControlProofs.")))
    if built.returncode:
        raise ValueError((built.stdout + built.stderr)[-2000:])
    result = lake("env", "lean", "--json", "-DwarningAsError=true", "Solution.lean")
    messages = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
    if result.returncode and not any(m["severity"] == "error" for m in messages):
        raise ValueError(result.stderr[-2000:] or "lean_failed")
    return {"status": "failed" if result.returncode else "passed", "diagnostics": messages}


def run(args):
    if args.command == "doctor":
        tools = {tool: shutil.which(tool) for tool in ("lake", "lean")}
        return {"status": "ready" if all(tools.values()) else "missing_tools", "tools": tools}
    if args.command == "task":
        entries = api("tasks")
        if args.action == "list":
            return [e for e in entries if not args.area or e["task"]["problem"] == args.area]
        choices = [e for e in entries if e["task"]["id"] == args.task_id
                   and (args.version is None or e["task"]["version"] == args.version)]
        if not choices:
            raise ValueError("task_not_found")
        entry = max(choices, key=lambda e: e["task"]["version"])
        if args.action == "show":
            return entry
        return checkout(entry, args.out or Path(args.task_id))
    if args.command == "submission":
        return api("submissions/" + args.submission_id, private=True)
    card, inputs = workspace()
    if args.command == "check":
        return check(card, args.fetch_cache)
    solution = Path("Solution.lean")
    if solution.is_symlink() or not solution.is_file():
        raise ValueError("expected_regular_solution_file")
    source = solution.read_bytes()
    result = api("submissions", {"task": card["id"], "version": card["version"],
                                 "inputs_sha256": inputs, "source": source.decode()}, private=True)
    if result["submission_sha256"] != digest(source) or result["inputs_sha256"] != inputs:
        raise ValueError("receipt_mismatch")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor")
    actions = commands.add_parser("task").add_subparsers(dest="action", required=True)
    actions.add_parser("list").add_argument("--area")
    for action in ("show", "checkout"):
        item = actions.add_parser(action)
        item.add_argument("task_id")
        item.add_argument("--version", type=int)
        if action == "checkout":
            item.add_argument("--out", type=Path)
    commands.add_parser("check").add_argument("--fetch-cache", action="store_true")
    commands.add_parser("submit")
    query = commands.add_parser("submission")
    query.add_argument("action", choices=["show"])
    query.add_argument("submission_id")
    try:
        result = run(parser.parse_args())
    except (OSError, ValueError, KeyError, http.client.HTTPException) as error:
        print(json.dumps({"status": "error", "diagnostic": str(error)}))
        return 2
    print(json.dumps(result, ensure_ascii=False))
    if isinstance(result, dict):
        if result.get("status") in ("failed", "rejected"):
            return 1
        if result.get("status") in ("environment_error", "missing_tools"):
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
