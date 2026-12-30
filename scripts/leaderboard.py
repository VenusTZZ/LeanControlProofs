"""Associate proof files with merged GitHub PRs, even from shallow checkouts."""

import json
import re
import sys
from urllib.parse import urlencode
from urllib.request import urlopen

from prepare_task import ROOT


def github(endpoint):
    with urlopen("https://api.github.com/repos/VenusTZZ/LeanControlProofs/" + endpoint,
                 timeout=6) as response:
        return json.load(response)


def lookup(path):
    # PRs in this repo add a single proof. Never infer authorship from a branch name.
    commits = github("commits?" + urlencode({"sha": "master", "path": path, "per_page": 1}))
    if not commits:
        return None
    for pr in github(f"commits/{commits[0]['sha']}/pulls"):
        if not pr["merged_at"] or pr["base"]["ref"] != "master":
            continue
        files = github(f"pulls/{pr['number']}/files")
        if len(files) == 1 and files[0]["filename"] == path and files[0]["status"] == "added":
            return {"number": pr["number"], "author": pr["user"]["login"],
                    "merged_at": pr["merged_at"], "title": pr["title"]}
    return None


def leaderboard(task, version, cache):
    entries, pending = {}, []
    for proof in sorted((ROOT / "proofs" / task / f"v{version}").glob("*.lean")):
        if not re.fullmatch(r"[A-Za-z0-9_-]+\.lean", proof.name):
            continue
        path = proof.relative_to(ROOT).as_posix()
        try:
            pr = cache.get(path) or lookup(path)
        except (OSError, ValueError) as exc:
            print(f"Unable to resolve PR for {path}: {exc}", file=sys.stderr)
            pr = None
        if pr:
            entries[pr["number"]] = dict(pr, path=path)
        else:
            pending.append(path)
    return sorted(entries.values(), key=lambda p: (p["merged_at"], p["number"])), pending
