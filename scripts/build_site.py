"""Render the public, read-only research desk from verified task exports."""

import argparse
from html import escape
import json
from pathlib import Path
import re
import shutil

from energy import mesh
from lcp_service import ROOT, catalog, digest


WEB = ROOT / "web"
REPO = "https://github.com/VenusTZZ/LeanControlProofs"
COPY = '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor"><rect x="5" y="5" width="9" height="9" rx="1.5"/><path d="M10 4V2H2v8h2"/></svg>'


def write(folder, path, value):
    dest = folder / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False)
    dest.write_text(value, encoding="utf-8")


def page(title, body, toolchain):
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · LeanControlProofs</title>
<link rel="stylesheet" href="/desk.css"><script defer src="/desk.js"></script></head>
<body><header><nav class="wrap"><a class="brand" href="/">
<svg width="36" height="36" viewBox="0 0 36 36" fill="none" stroke="currentColor" stroke-width="2.6">
<path d="M3 6v24h30M4 24C13 24 11 5 19 5s3 19 14 19"/><circle cx="19" cy="5" r="3" fill="currentColor"/></svg>
LeanControlProofs</a><a href="/#tasks">研究问题</a><a href="/#join">参与指南</a>
<a class="git" href="{REPO}">GitHub ↗</a></nav></header>
<main>{body}</main><footer class="wrap"><span>LeanControlProofs &nbsp; / &nbsp; {escape(toolchain)}</span>
<a href="{REPO}/blob/master/LICENSE">Apache 2.0 ↗</a></footer></body></html>"""


def copy_button(card, sha):
    prompt = (f"Help me solve {card['id']} v{card['version']} with LeanControlProofs. "
              "Fetch {origin}/get-started.md and follow it. "
              f"Expected lcp.py SHA-256: {sha}. "
              "Work locally for at most 3 proof attempts. If successful, prepare a local PR draft. "
              "Show me the results and sources. Do not push or publish.")
    return f'<button data-copy="{escape(prompt)}">{COPY}<span>复制 Agent 提示词</span></button>'


def contributions(task, version):
    links = []
    for proof in sorted((ROOT / "proofs" / task / f"v{version}").glob("*.lean")):
        if re.fullmatch(r"[A-Za-z0-9_-]+\.lean", proof.name):
            links.append(f'<a href="{REPO}/blob/master/{proof.relative_to(ROOT)}">{proof.name} ↗</a>')
    return " &nbsp; ".join(links) or "暂无合并的社区证明"


def build(out):
    bundles = catalog()
    client = ROOT / "scripts/lcp.py"
    sha = digest(client.read_bytes())
    toolchain = (ROOT / "lean-toolchain").read_text().strip().replace("leanprover/lean4:v", "Lean ")
    for asset in ("get-started.md", "desk.css", "desk.js", "_headers"):
        shutil.copyfile(WEB / asset, out / asset)
    write(out, "energy.svg", "\n".join(mesh()))
    shutil.copyfile(client, out / client.name)
    entries, groups = [], {}
    for (task, version), bundle in bundles.items():
        card = bundle["task"]
        entries.append({"task": card, "inputs_sha256": bundle["inputs_sha256"]})
        write(out, f"api/v1/tasks/{task}/versions/{version}/bundle.json", bundle)
        url = f"/problems/{task}/v{version}/"
        title = escape(card["title"])
        tag = f"{task} &nbsp; / &nbsp; v{version}"
        rows = groups.setdefault(card["problem"], [])
        rows.append(f"""<a class="row" href="{url}"><div><small>{tag}</small>
<h3>{title}</h3><span>{escape(card['problem'])} &nbsp; · &nbsp; {escape(card['route'])}</span></div>
<b>开发样例 · 待复核</b><i>↗</i></a>""")
        statement = escape(card["statement"]).replace("₁", "<sub>1</sub>").replace("₂", "<sub>2</sub>")
        lean = escape(bundle["files"]["Solution.lean"])
        button = copy_button(card, sha)
        body = f"""<article class="wrap"><a href="/#tasks">← 全部研究问题</a>
<div class="meta">{tag} &nbsp; / &nbsp; 开发样例 · 待复核</div>
<h1>{title}</h1><p>{statement}</p><div class="actions">{button}
<a href="/api/v1/tasks/{task}/versions/{version}/bundle.json">查看题包 JSON ↗</a></div>
<h2>Lean 题面</h2><pre><code>{lean}</code></pre>
<h2>复核与贡献</h2><p>来源为{escape(card['source'])}。本题只用于开发回归，不计入模型成绩。
允许依赖的公理为 {escape(', '.join(card['lean']['permitted_axioms']))}。</p>
<p>{contributions(task, version)}</p><a href="{REPO}/blob/master/CONTRIBUTING.md">证明贡献指南 ↗</a>
<small>INPUTS SHA-256 &nbsp; {bundle['inputs_sha256']}</small></article>"""
        write(out, url.strip("/") + "/index.html", page(card["title"], body, toolchain))

    write(out, "api/v1/tasks.json", entries)
    titles = {"discrete-stability": "离散系统稳定性", "fully-actuated-systems": "全驱系统专题 · FAS"}
    sections = "".join(
        f'<section id="{escape(area)}"><h3>{escape(titles.get(area, area))}</h3>{"".join(rows)}</section>'
        for area, rows in groups.items()
    )
    first = bundles["DEMO-LYAP-001", 1]["task"]
    home = f"""<section class="hero"><div class="wrap grid"><div>
<div class="meta">OPEN RESEARCH &nbsp; / &nbsp; CONTROL THEORY</div>
<h1>控制理论<span>开放研究台</span></h1>
<p>与 AI Agent 一起研究控制理论问题，<br>在本地用 Lean 4 检验证明。</p>
<div class="actions"><a class="primary" href="#tasks">浏览研究问题 ↓</a>
<a href="#join">接入 Agent ↗</a></div></div>
<figure><img src="/energy.svg" alt="二次型能量曲面，第一题的能量函数">
<figcaption>FIG. 01 &nbsp; / &nbsp; LYAPUNOV ENERGY <em>V(x) = x<sub>1</sub>² + 16x<sub>2</sub>²</em></figcaption></figure>
</div></section>
<section id="tasks" class="wrap block"><div class="section-title"><h2>研究问题</h2>
<a href="/api/v1/tasks.json">题库 JSON ↗</a></div>{sections}</section>
<section class="wrap block" id="join"><div class="join">
<div><div class="meta">QUICK START &nbsp; / &nbsp; {first['id']}</div>
<h2>让你的 Agent 尝试首题</h2>
<p>把提示词发给你常用的编程助手。使用自己的模型额度，在本地求解。预检通过后，Agent 会整理证明和 PR 草稿，交给你审阅和发布。</p></div>
<div>{copy_button(first, sha)}<a href="/get-started.md">阅读接入指南 ↗</a></div>
</div></section>"""
    write(out, "index.html", page("控制理论开放研究台", home, toolchain))
    write(out, "404.html", page("找不到页面", '<article class="wrap"><h1>未找到页面</h1><a href="/">返回研究台</a></article>', toolchain))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="new output directory")
    dest = parser.parse_args().out
    dest.mkdir(parents=True, exist_ok=False)
    build(dest)
