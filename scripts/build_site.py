"""Render the public, read-only research desk from verified task exports."""

import argparse
from html import escape
import json
from pathlib import Path
import shutil

from energy import mesh
from leaderboard import leaderboard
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


AREAS = {"discrete-stability": "离散稳定性", "fully-actuated-systems": "全驱系统"}
ICONS = {
    "book": "M12 6Q7 2 2 5v15q5-3 10 1 5-4 10-1V5q-5-3-10 1v15",
    "shield": "M12 2l9 4v6q0 6-9 10-9-4-9-10V6z M8 12l3 3 5-6",
    "pr": "M5 7v10M17 5a3 3 0 0 1 3 3v9M17 2l-3 3 3 3M5 3a2 2 0 1 0 .01 0M5 17a2 2 0 1 0 .01 0M20 17a2 2 0 1 0 .01 0",
    "search": "M17 17l5 5M11 3a8 8 0 1 0 .01 0",
    "arrow": "M3 12h18m-7-7 7 7-7 7",
}


def icon(name):
    return (f'<svg aria-hidden="true" class="icon" viewBox="0 0 24 24" stroke="currentColor" '
            f'fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
            f'<path d="{ICONS[name]}"/></svg>')


def page(title, body, toolchain, review=False):
    active = 'aria-current="page"'
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · LeanControlProofs</title>
<link rel="stylesheet" href="/desk.css"><script defer src="/desk.js"></script>
{'<script defer src="/review.js"></script>' if review else ''}</head>
<body><header><nav class="wrap"><a class="brand" href="/">
<svg viewBox="0 0 50 36" width="46" aria-hidden="true">
<path fill="#78a9ff" d="M0 35l16-11h32L32 35Z"/>
<path fill="#0739e4" d="M0 24l16-11h32L32 24Z"/>
<path fill="#3070ff" d="M0 13L16 2h32L32 13Z"/></svg>LeanControlProofs</a>
<div class="tabs"><a href="/" {'' if review else active}>{icon('book')}新题研究</a>
<a href="/review/" {active if review else ''}>{icon('shield')}论文核查</a></div>
<a class="guide" href="/#join">参与指南</a>
<a class="git" href="{REPO}"><svg viewBox="0 0 24 24" width="23" aria-hidden="true">
<path fill="currentColor" d="M12 .7a11.5 11.5 0 0 0-3.64 22.4c.57.1.78-.25.78-.56v-2.2c-3.2.68-3.87-1.36-3.87-1.36-.52-1.32-1.28-1.67-1.28-1.67-1.04-.71.08-.7.08-.7 1.15.08 1.76 1.18 1.76 1.18 1.02 1.76 2.69 1.25 3.35.96.1-.74.4-1.25.73-1.54-2.55-.29-5.24-1.28-5.24-5.68 0-1.26.45-2.28 1.18-3.08-.12-.29-.51-1.46.11-3.04 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.76 0c2.2-1.49 3.17-1.18 3.17-1.18.62 1.58.23 2.75.11 3.04a4.45 4.45 0 0 1 1.18 3.08c0 4.41-2.69 5.39-5.25 5.67.42.36.78 1.06.78 2.14v3.2c0 .31.21.66.79.56A11.5 11.5 0 0 0 12 .7"/></svg>GitHub ↗</a></nav></header>
<main>{body}</main><footer class="wrap"><span>LeanControlProofs · {escape(toolchain)}</span>
<a href="/api/v1/tasks.json">题库 JSON</a>
<a href="{REPO}/blob/master/LICENSE">Apache 2.0 ↗</a></footer></body></html>"""


def copy_button(card, sha):
    prompt = (f"Help me solve {card['id']} v{card['version']} with LeanControlProofs. "
              "Fetch {origin}/get-started.md and follow it. "
              f"Expected lcp.py SHA-256: {sha}. "
              "Work locally for at most 3 proof attempts. If successful, prepare a local PR draft. "
              "Show me the results and sources. Do not push or publish.")
    return f'<button data-copy="{escape(prompt)}">{COPY}<span>复制 Agent 提示词</span></button>'


def board(merged, pending):
    rows = []
    for rank, pr in enumerate(merged, 1):
        number = int(pr['number'])
        rows.append(f"""<li><b>{rank:02}</b><div><a href="{REPO}/pull/{number}">
#{number} · {escape(pr['title'])}&nbsp;↗</a><small>@{escape(pr['author'])} · {escape(pr['merged_at'][:10])} UTC</small></div>
<a href="{REPO}/blob/master/{escape(pr['path'])}">查看证明 ↗</a></li>""")
    if not rows and not pending:
        rows.append('<li>暂无合入证明。完成本题后，可按贡献指南提交首份证明。</li>')
    for path in pending:
        rows.append(f'<li><a href="{REPO}/commits/master/{escape(path)}">{escape(Path(path).name)} ↗</a>PR 信息待核实</li>')
    return f"""<section id="leaderboard"><h2>合入贡献榜 <span>{len(merged)}</span></h2>
<p>仅收录当前版本已合入 master 的证明 PR，按合入时间从早到晚排列。</p>
<ol>{''.join(rows)}</ol></section>"""


def build(out):
    bundles = catalog()
    client = ROOT / "scripts/lcp.py"
    sha = digest(client.read_bytes())
    toolchain = (ROOT / "lean-toolchain").read_text().strip().replace("leanprover/lean4:v", "Lean ")
    for asset in ("get-started.md", "desk.css", "desk.js", "review.js", "_headers"):
        shutil.copyfile(WEB / asset, out / asset)
    write(out, "energy.svg", "\n".join(mesh()))
    shutil.copyfile(client, out / client.name)
    cache = json.loads((WEB / "merged-proofs.json").read_text())
    entries, groups, boards = [], {}, []
    for (task, version), bundle in bundles.items():
        card = bundle["task"]
        entries.append({"task": card, "inputs_sha256": bundle["inputs_sha256"]})
        write(out, f"api/v1/tasks/{task}/versions/{version}/bundle.json", bundle)
        url = f"/problems/{task}/v{version}/"
        title = escape(card["title"])
        area = card["problem"]
        label = escape(AREAS.get(area, area))
        merged, pending = leaderboard(task, version, cache)
        boards.append(dict(task=task, version=version, merged=merged, pending=pending))
        rows = groups.setdefault(area, [])
        rows.append(f"""<div class="row" data-area="{escape(area)}">
<a class="task" href="{url}"><code>{task}</code><strong>{title}</strong>
<span class="badge">{label}</span><span class="state">待复核</span></a>
<a class="count" href="{url}#leaderboard" aria-label="{task} v{version} 合入贡献榜">
{icon('pr')}{len(merged)}{' + ?' if pending else ''}{icon('arrow')}</a></div>""")
        statement = escape(card["statement"])
        lean = escape(bundle["files"]["Solution.lean"])
        body = f"""<article class="wrap"><a href="/#tasks">← 研究题库</a>
<div class="meta">{task} · v{version} <span class="badge">{label}</span><span class="state">待复核</span></div>
<h1>{title}</h1><p>{statement}</p><div class="actions">{copy_button(card, sha)}
<a href="/api/v1/tasks/{task}/versions/{version}/bundle.json">查看题包 JSON ↗</a></div>
{board(merged, pending)}
<h2>Lean 题面</h2><pre><code>{lean}</code></pre>
<h2>复核与贡献</h2><p>来源为{escape(card['source'])}。本题只用于开发回归，不计入模型成绩。
允许依赖的公理为 {escape(', '.join(card['lean']['permitted_axioms']))}。</p>
<a href="{REPO}/blob/master/CONTRIBUTING.md">证明贡献指南 ↗</a>
<small>INPUTS SHA-256 &nbsp; {bundle['inputs_sha256']}</small></article>"""
        write(out, url.strip("/") + "/index.html", page(card["title"], body, toolchain))

    write(out, "api/v1/tasks.json", entries)
    write(out, "api/v1/leaderboards.json", boards)
    options = ''.join(f'<option value="{escape(a)}">{escape(AREAS.get(a,a))}</option>' for a in groups)
    sections = ''.join(f'<div id="{escape(a)}">{"".join(rows)}</div>' for a, rows in groups.items())
    first = bundles["DEMO-LYAP-001", 1]["task"]
    total = sum(len(item["merged"]) for item in boards)
    home = f"""<section class="hero"><div class="wrap grid"><div>
<h1>控制理论<span>开放研究台</span></h1>
<p>与 AI 协作探索控制理论，用 Lean 4 验证每一步证明。</p>
<div class="stats"><span><b>{len(entries)}</b>研究题目</span><span><b>{len(groups)}</b>研究方向</span>
<span><b>{total}</b>已合入证明</span></div></div>
<img src="/energy.svg" alt="鞍面 z = x² − y² 与通往原点的示意轨迹"></div></section>
<section id="tasks" class="wrap block"><div class="toolbar"><h2>研究题库 <span id="total" aria-live="polite">{len(entries)}</span></h2>
<label class="search">{icon('search')}<input id="filter" type="search" aria-label="搜索题目或编号" placeholder="搜索题目或编号"></label>
<select id="area" aria-label="研究方向"><option value="">全部方向</option>{options}</select></div>
<div class="columns"><span>题目编号</span><span>研究题目</span><span>研究方向</span><span>状态</span><span>合入 PR</span></div>
{sections}<p hidden id="empty">没有匹配的题目。<button class="link" id="reset">重置筛选</button></p></section>
<section class="wrap block" id="join"><div class="panel join">
<div><h2>让你的 Agent 尝试首题</h2>
<p>复制提示词交给编程助手，在本地求解 {first['id']}。预检通过后，审阅证明和 PR 草稿，再决定是否发布。</p></div>
<div>{copy_button(first, sha)}<a href="/get-started.md">阅读接入指南 ↗</a></div>
</div></section>"""
    write(out, "index.html", page("控制理论开放研究台", home, toolchain))
    review = (WEB / "review.html").read_text().replace("{{search}}", icon("search"))
    write(out, "review/index.html", page("论文核查", review, toolchain, review=True))
    write(out, "404.html", page("找不到页面", '<article class="wrap"><h1>未找到页面</h1><a href="/">返回研究台</a></article>', toolchain))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="new output directory")
    dest = parser.parse_args().out
    dest.mkdir(parents=True, exist_ok=False)
    build(dest)
