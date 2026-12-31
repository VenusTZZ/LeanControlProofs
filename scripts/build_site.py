"""Render the public, read-only research desk from verified task exports."""

import argparse
from html import escape
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import shutil
import tarfile
from urllib.request import urlopen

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
    "layers": "M2 7l10-5 10 5-10 5z M2 12l10 5 10-5 M2 17l10 5 10-5",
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
<link rel="preload" href="/heading.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/desk.css"><script defer src="/desk.js"></script>
{'<script type="module" src="/review.js"></script>' if review else ''}</head>
<body><header><nav class="wrap"><a class="brand" href="/">
{icon('layers')}LeanControlProofs</a>
<div class="tabs"><a href="/" {'' if review else active}>新题研究</a>
<a href="/review/" {active if review else ''}>论文核查</a></div>
<a class="guide" href="/#join">参与指南</a>
<a class="git" href="{REPO}">GitHub ↗</a></nav></header>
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


def copy_pdfjs(out):
    # Serve both modules locally. No third-party code or PDF content crosses
    # origins at review time. Only read the pinned browser files from npm.
    archive = "pdfjs-dist-6.5.438.tgz"
    expected = "7461aefcd27c4ef0dd76f9ca5760f09466eb6b3f934432670c12132e7b3d6faa"
    cache = ROOT / ".lake" / archive
    if cache.exists():
        data = cache.read_bytes()
    else:
        with urlopen("https://registry.npmjs.org/pdfjs-dist/-/" + archive, timeout=60) as response:
            data = response.read(12 * 1024 * 1024)
    if digest(data) != expected:
        raise ValueError(f"PDF.js checksum mismatch. Check the download and {cache}")
    if not cache.exists():
        cache.parent.mkdir(exist_ok=True)
        cache.write_bytes(data)
    with tarfile.open(fileobj=BytesIO(data), mode="r:gz") as package:
        for source, target in [("build/pdf.min.mjs", "pdf.min.mjs"),
                               ("build/pdf.worker.min.mjs", "pdf.worker.min.mjs"),
                               ("LICENSE", "pdfjs-LICENSE.txt")]:
            (out / target).write_bytes(package.extractfile("package/" + source).read())
        for member in package:
            path = PurePosixPath(member.name)
            if member.isfile() and str(path.parent) in ("package/cmaps", "package/standard_fonts"):
                folder = out / path.parent.name
                folder.mkdir(exist_ok=True)
                (folder / path.name).write_bytes(package.extractfile(member).read())


def build(out):
    bundles = catalog()
    client = ROOT / "scripts/lcp.py"
    sha = digest(client.read_bytes())
    toolchain = (ROOT / "lean-toolchain").read_text().strip().replace("leanprover/lean4:v", "Lean ")
    for asset in ("get-started.md", "desk.css", "desk.js", "review.js", "matrix.mjs", "paper.mjs", "extract.js", "_headers",
                  "heading.woff2", "OFL.txt", "phase.webp", "review.webp"):
        shutil.copyfile(WEB / asset, out / asset)
    copy_pdfjs(out)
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
{len(merged)}{' + ?' if pending else ''}{icon('arrow')}</a></div>""")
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
<img src="/phase.webp" width="1536" height="1024" alt="一只手用铅笔画出向内收敛的轨迹"></div></section>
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
