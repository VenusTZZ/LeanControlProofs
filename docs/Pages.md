# 方案 A · 静态研究台

Git 保存权威题卡、模型和合并的证明。Cloudflare Pages 发布只读页面和题包。参与者使用已有的 Agent、模型额度和本地 Lean，自己决定是否通过 GitHub PR 贡献证明。部署不需要常驻应用服务器、模型密钥或 Task 04 的共享令牌。

## 在本机预览

在仓库根目录使用 Python 3.10+。输出目录必须是新目录，避免旧文件进入公开站点。

```bash
python3 -m venv .lake/task-env
source .lake/task-env/bin/activate
python -m pip install jsonschema==4.26.0
python scripts/test_static.py -v
preview=$(mktemp -d)
python scripts/build_site.py "$preview/site"
python -m http.server 8080 --bind 127.0.0.1 --directory "$preview/site"
```

访问 [本地研究台](http://127.0.0.1:8080/)，选择题目并复制提示词。不要直接双击 HTML，资源和 CLI 都使用站点根路径。另一终端可从仓库根目录验证只读客户端。

```bash
export LCP_SITE=http://127.0.0.1:8080
export LCP="$PWD/scripts/lcp.py"
python3 "$LCP" task list
python3 "$LCP" task checkout DEMO-LYAP-001 --version 1 --out "$(mktemp -d)/solver"
```

设置 `LCP_SITE` 后，客户端通过 HTTPS 或本地预览地址读取 `/api/v1/tasks.json` 和 `/api/v1/tasks/{id}/versions/{version}/bundle.json`。使用 [Task 02 的导出器](../scripts/prepare_task.py)核对题包，构建时仅复制公开文件。模板不含参考解。静态模式禁用 `submit` 和回执查询。需要演练本地服务时先 `unset LCP_SITE`，再按[本地协议](../protocol/README.md)操作。

[静态接入文档](../web/get-started.md)发布为站点根目录的 `/get-started.md`，独立于仓库根目录的本地试点指南。复制按钮从当前站点地址和客户端文件计算接入信息。摘要能发现文件变化，仍需信任发布站点。

## 公网接入检查

目前的[研究台](https://leancontrolproofs.tzz1601677496.workers.dev/)使用 Cloudflare Workers 静态资源托管。从仓库根目录用本地客户端验证线上题库，运行以下命令。

```bash
LCP_TEST_SITE=https://leancontrolproofs.tzz1601677496.workers.dev python scripts/test_static.py -v
```

测试下载首题并对比仓库锁文件，不执行下载的 Lean 代码。它检查的是本地客户端与线上题库的兼容性。部署后还需核对线上 `/lcp.py` 与首页提示词中的 SHA-256，并用下载的客户端重试。使用代理的环境请保留 `HTTPS_PROXY` 和 `NO_PROXY`。本地试点的令牌和请求始终走回环地址。

## Cloudflare Pages 设置

建议在代码合入后使用 [GitHub 集成](https://developers.cloudflare.com/pages/configuration/git-integration/github-integration/)。为该项目只授权目标仓库，初期关闭未审查分支的预览构建。

| 配置 | 值 |
| --- | --- |
| 仓库 | `VenusTZZ/LeanControlProofs` |
| 生产分支 | `master` |
| 根目录 | 仓库根目录 |
| 框架 | 无 |
| 构建命令 | `python3 -m pip install jsonschema==4.26.0 && python3 scripts/build_site.py dist` |
| 输出目录 | `dist` |

也可将生成目录的内容打包，在独立的 Direct Upload 项目中手动预览。Git 集成和手动上传是不同的项目模式。仅发布生成目录，禁止把仓库根目录、工作区、SQLite 数据库或令牌放入公开目录。部署后检查实际域名的首页、题目页、提示词、客户端下载和题包校验。当前代码中没有绑定域名。

## 生成本地贡献包

在解题目录中保留原来的 `LCP_SITE` 和 `LCP`。完成本地预检后，将以下参数替换为真实信息，输出目录须为仓库外的新目录。

```bash
python3 "$LCP" pr prepare energy-example --out ../review \
  --idea "证明思路和新增内容" \
  --prior-work "作者、题名、年份、链接和借鉴部分" \
  --libraries "库名、版本、上游链接、实际使用的引理或策略" \
  --ai "Agent、尝试次数、协助内容及限制"
```

命令重新下载题包，核对锁文件、模板声明和大小限制，再对当前解答运行本地 Lean。预检失败返回 1 和诊断，输入或环境错误返回 2。已有输出目录不会被覆盖。命令只检查披露字段非空，引用准确性和证明文件名是否已被占用仍需人工核对。

成功时 JSON 返回 `prepared`、建议标题、目录、相对路径和证明摘要。核对 `../review/PR.md` 及证明后，从最新的 `master` 新建分支，仅复制 `../review/proofs/` 下的一个文件到仓库同路径。PR 正文使用草稿内容。客户端不操作 Git、不上传解答，也不需要 GitHub 令牌。

## PR 与复核

[工作流](../.github/workflows/proof.yml)对所有目标为 `master` 的 PR 检查 Git 差异、运行静态客户端测试并构建研究台。涉及 `proofs/` 的改动还必须通过 `comparator`。它读取目标分支上的任务和工具，从 Git 合并树提取唯一新增的普通证明文件，拒绝夹带改动。先获取锁定依赖的缓存，再写入待验证源码。执行 Lake 沙箱版比较器，禁止使用本地免沙箱选项。

在 GitHub 上首次确认 `Required Checks` 成功后，编辑 `master` 的规则集，开启 Require status checks to pass，选择来源为 GitHub Actions 的 `Required Checks`，并要求合并前分支保持最新。普通 PR 会跳过 `comparator`，不要单独把它设为必需检查。证明 PR 的验收失败、取消或跳过时，汇总检查应失败。

维护者仍需审阅工作流、验收脚本和权威题面变更，避免同名检查替换实际验证逻辑。页面列出的合并文件只表示 Git 收录状态，不自动认定为已同行复核或正式成绩。证明提交要求见[贡献说明](../CONTRIBUTING.md)。
