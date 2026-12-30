"""Check one local development submission with Lean's Lake comparator."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from jsonschema import ValidationError

from prepare_task import RESEARCH, ROOT, prepare


def classify(result, name):
    """Lake 4.36 also returns 1 for infrastructure errors. Fail closed on unknown output."""
    output = result.stdout
    lines = output.splitlines()
    accepted = "Lean default kernel accepts the solution"
    if result.returncode == 0 and accepted in lines and "Your solution is okay!" in lines:
        return 0, "verified", accepted

    if result.returncode == 1:
        for line in lines:
            if line.startswith("bwrap:"):
                return 2, "sandbox_error", line
            if line.startswith("error: Illegal axiom detected:"):
                return 1, "forbidden_axiom", line
            if line == f"error: Challenge and solution theorem statement do not match: '{name}'":
                return 1, "statement_mismatch", line
            if line == f"error: Challenge and solution constant kind don't match: '{name}'":
                return 1, "wrong_declaration", line
            if f"Constant {name} not found in environment." in line and "PANIC" in line:
                return 1, "missing_theorem", line
            if re.match(r"error: LeanControlProofs/Solution\.lean:\d+:\d+:", line):
                return 1, "proof_error", line

    return 2, "comparator_error", output.strip()[-2000:]


def check(args, work, receipt):
    directory = RESEARCH / "tasks" / args.task_id / f"v{args.version}"
    prepare(directory, work)
    receipt["inputs_sha256"] = hashlib.sha256((work / "inputs.sha256").read_bytes()).hexdigest()
    receipt["toolchain"] = (work / "lean-toolchain").read_text().strip()
    lean = json.loads((work / "task.json").read_bytes())["lean"]
    name = f"{lean['namespace']}.{lean['theorem']}"

    # Only the source file comes from the solver. Keep the imports and opening command fixed.
    submission = args.source.read_bytes()
    receipt["submission_sha256"] = hashlib.sha256(submission).hexdigest()
    template = (work / "Solution.lean").read_bytes()
    header, declaration, _ = template.partition(b"public theorem ")
    if not declaration or not submission.startswith(header):
        return 1, "header_mismatch", "Preserve the template through the open command."

    # The comparator reads only the challenge's type. Its placeholder is never a solution.
    model_dir = work / "LeanControlProofs"
    challenge = template.removesuffix(b"  skip\n") + b"  sorry\n"
    (model_dir / "Challenge.lean").write_bytes(challenge)
    config = {
        "challenge_module": "LeanControlProofs.Challenge",
        "solution_module": "LeanControlProofs.Solution",
        "theorem_names": [name],
        "permitted_axioms": lean["permitted_axioms"],
    }
    (work / "comparator.json").write_text(json.dumps(config))
    command = ["lake", "comparator"]
    if args.trusted_local:
        # For our own regression fixtures only. No automatic fallback if bwrap fails.
        packages = ROOT / ".lake/packages"
        manifest = json.loads((work / "lake-manifest.json").read_bytes())
        for package in manifest["packages"]:
            # Lake quotes identifiers such as «doc-gen4» only in the manifest.
            folder = package["name"].strip("«»")
            if not (packages / folder / package["configFile"]).is_file():
                return 2, "missing_dependencies", f"Missing local package: {package['name']}"
        (work / ".lake").mkdir()
        (work / ".lake/packages").symlink_to(packages, target_is_directory=True)
        command.append("--inadvisably-no-sandbox")

    env = os.environ.copy()
    for key in ("LEAN_PATH", "LEAN_SRC_PATH", "ELAN_TOOLCHAIN", "COMPARATOR_BWRAP"):
        env.pop(key, None)
    if args.fetch_cache:
        # Materialize only the trusted task dependencies before introducing PR source.
        targets = [m for m in lean["imports"] if m.startswith("Mathlib.")]
        cache = subprocess.run(
            ["lake", "exe", "cache", "get", "Mathlib.Basic.Real.Basic", *targets],
            cwd=work, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        if cache.returncode:
            return 2, "cache_error", cache.stdout[-2000:]
    (model_dir / "Solution.lean").write_bytes(submission)
    result = subprocess.run(
        command, cwd=work, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    )
    return classify(result, name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task_id")
    parser.add_argument("version", type=int)
    parser.add_argument("source", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fetch-cache", action="store_true", help="prepare Mathlib cache for sandboxed CI")
    mode.add_argument(
        "--trusted-local", action="store_true",
        help="disable Lake's sandbox for trusted local fixtures only; executes arbitrary Lean code",
    )
    args = parser.parse_args()
    receipt = {
        "task": args.task_id,
        "version": args.version,
        "mode": "trusted_local" if args.trusted_local else "lake_sandbox",
    }
    try:
        with TemporaryDirectory() as temp:
            code, reason, diagnostic = check(args, Path(temp) / "project", receipt)
    except (OSError, ValueError, ValidationError) as error:
        code, reason, diagnostic = 2, "setup_error", str(error)
    receipt.update(
        status=("accepted", "rejected", "environment_error")[code],
        reason=reason,
        diagnostic=diagnostic,
    )
    print(json.dumps(receipt, ensure_ascii=False))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
