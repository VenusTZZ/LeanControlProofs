"""Export an answer-free development task from a trusted repository checkout."""

import argparse
import hashlib
import json
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError


ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / "research"
ENVIRONMENT = ("lean-toolchain", "lakefile.toml", "lake-manifest.json")


def task_inputs(directory):
    """The only local modules in the solver bundle are explicit task inputs."""
    raw = (directory / "task.json").read_bytes()
    task = json.loads(raw)
    schema = json.loads((RESEARCH / "task.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(task)
    if directory != RESEARCH / "tasks" / task["id"] / f"v{task['version']}":
        raise ValueError("task id or version does not match its directory")

    files = {name: (ROOT / name).read_bytes() for name in ENVIRONMENT}
    files["task.json"] = raw
    lean = task["lean"]
    for module in lean["imports"]:
        if module.startswith("LeanControlProofs."):
            path = module.replace(".", "/") + ".lean"
            files[path] = (ROOT / path).read_bytes()

    imports = "\n".join(f"public import {name}" for name in lean["imports"])
    template = (
        f"module\n\n{imports}\n\nopen {lean['namespace']}\n\n"
        f"public theorem {lean['namespace']}.{lean['theorem']} :\n"
        f"    {lean['type']} := by\n  skip\n"
    )
    files["Solution.lean"] = template.encode()
    return files


def lockfile(files):
    return "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items())
    )


def prepare(directory, output):
    files = task_inputs(directory)
    lock = (directory / "inputs.sha256").read_text(encoding="utf-8")
    if lock != lockfile(files):
        raise ValueError("task inputs differ from inputs.sha256")
    # Never mix in an existing build tree or overwrite an agent's work.
    output.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    (output / "inputs.sha256").write_text(lock, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task_id")
    parser.add_argument("version", type=int)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path, help="new workspace outside the repository")
    mode.add_argument(
        "--print-lock", action="store_true", help="print proposed checksums for review"
    )
    args = parser.parse_args()
    directory = RESEARCH / "tasks" / args.task_id / f"v{args.version}"
    try:
        if args.print_lock:
            print(lockfile(task_inputs(directory)), end="")
        else:
            if args.out.resolve().is_relative_to(ROOT):
                raise ValueError("choose a workspace outside the repository")
            prepare(directory, args.out)
    except (OSError, ValueError, ValidationError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
