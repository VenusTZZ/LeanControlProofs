"""Check one added proof from a Git merge tree, using only base-branch tooling."""

from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from prepare_task import RESEARCH, ROOT


def git(*args):
    return subprocess.check_output(["git", *args])


def extract(base, merge):
    # Reject mixed changes including modifications to checker, workflows or lockfiles.
    changes = git("diff", "--raw", "--no-abbrev", "--no-renames", "-z", base, merge, "--")
    parts = changes.split(b"\0")
    if len(parts) != 3:
        raise ValueError("Expected one new proof and no other changes")
    metadata, path, _ = parts
    match = re.fullmatch(rb"proofs/([A-Z0-9-]+)/v([1-9][0-9]*)/([A-Za-z0-9_-]+)\.lean", path)
    if not match or not metadata.startswith(b":000000 100644 ") or not metadata.endswith(b" A"):
        raise ValueError("Add one regular file at proofs/TASK/vVERSION/NAME.lean")
    task, version = match[1].decode(), match[2].decode()
    if not (RESEARCH / "tasks" / task / f"v{version}" / "task.json").is_file():
        raise ValueError("Unknown task version")
    blob = metadata.split()[3].decode()
    if int(git("cat-file", "-s", blob)) > 1048576:
        raise ValueError("Proof exceeds 1 MiB")
    return task, version, git("cat-file", "blob", blob)


def main(merge):
    try:
        task, version, content = extract("HEAD", merge)
    except ValueError as error:
        raise SystemExit(str(error))
    with TemporaryDirectory() as tmp:
        proof = Path(tmp) / "Solution.lean"
        proof.write_bytes(content)
        return subprocess.call([sys.executable, str(ROOT / "scripts/check_submission.py"),
                                task, version, str(proof), "--fetch-cache"])


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
