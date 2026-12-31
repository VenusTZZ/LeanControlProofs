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

### 插画与字体

首页和论文核查页分别使用 [收敛轨迹](../web/phase.webp) 和 [波形核查](../web/review.webp) 两幅生成插画。构建时直接复制 WebP 原图，无需调用图像服务。标题使用随站点发布的 [Noto Serif CJK SC Bold 字体子集](../web/heading.woff2)，许可见 [SIL Open Font License](../web/OFL.txt)。子集只覆盖现有标题和导航常用字，新题名中缺少的字由系统字体补齐。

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

## 新题研究与合入贡献榜

首页可按题号、标题和研究方向筛选。题目详情中的贡献榜按合入时间排列，最早合入的证明排第一。同一题的不同版本分开统计。编号跳转至 GitHub PR，证明链接指向主分支上的文件。所有题的榜单另见站点路径 `/api/v1/leaderboards.json`。

构建时只检查 `proofs/<题号>/v<版本>/*.lean`。已核实的历史映射保存在 [merged-proofs.json](../web/merged-proofs.json)。对于新文件，[构建脚本](../scripts/leaderboard.py)从 GitHub 的主分支文件历史查找关联 PR，要求已合入 master，且仅新增这一份证明。GitHub 限流、网络错误、分支预览中尚未合入的文件及无法关联的提交均不计入排名，详情页保留文件历史入口。榜单随站点重新构建更新。维护者可以把已核实的 `lookup(path)` 结果按路径补入缓存，减少后续匿名 API 请求。

## 论文核查

访问 `/review/`，选择论文标题、DOI 或作者名。以 [NoFake](https://github.com/LagouSage/NoFake) 的单篇与作者两种工作方式，以及 [Paper Broadside](https://github.com/stlin256/paper-broadside) 的证据和回应记录为参考，针对控制理论复现设计了本地核查单。未引入这两个项目的代码或后台服务。

- 浏览器将检索词直接发送给 [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/)。标题和姓名最多返回 12 条相关结果。姓名检索可能混入同名作者，请用机构、ORCID 和代表作核对后再勾选论文。支持批量复制任务。
- DOI 可直接打开核查单。按 [Crossref 的更新关系](https://www.crossref.org/documentation/retrieve-metadata/retraction-watch/)区分针对本文的通知与本文所更新的其他作品。检索未命中、缺少通知或出版方更正均不能单独证明论文真假。
- 二维实线性时不变系统的复算只针对用户输入的矩阵。连续系统判定迹为负且行列式为正，离散系统用二阶 Jury 判据。将十进制输入等比放大为整数后做严格比较，边界等号不满足渐近稳定条件。矩阵以行优先顺序写入核查单。
- 页面不会下载全文、执行论文代码或调用付费模型。核查笔记和复算在当前页面内处理。切换或关闭前下载 JSON。把核查提示词交给外部 Agent 时，先检查其中的论文元数据和个人笔记。复现结果须结合原文、版本及作者回应独立复核。

### 用 Lean 重放二维矩阵判断

在论文核查页选择连续或离散系统，按行输入四个十进制数并点击「复算」。例如，离散矩阵 $A=\left(\begin{smallmatrix}0&-1\\1&0\end{smallmatrix}\right)$ 的行列式为 1，严格的 Schur 条件失败。将矩阵或系统类型改动后，页面会清除上一次结果。下载的文件有两种用途。

- 「下载 Lean 证明文件」生成 `MatrixReview.lean`。定理 `matrix_review` 直接断言输入矩阵满足相应谱条件或其否定。数值经整数缩放转为分数，论文元数据和笔记均不写入 Lean 源码。
- 「导出矩阵记录 JSON」保存 `matrixCheck`。选中论文后下载的完整核查单也包含这一字段。浏览器不运行 Lean。复核他人提供的记录时，优先从 JSON 用可信仓库的脚本重建证明，避免执行来源不明的 Lean 文件。

在按项目 README 配置好的仓库中，首次使用先构建两个依赖模块。把自己导出的文件放在仓库根目录，按文件类型选择命令。JSON 重放和测试使用 Node.js 20，无需额外 npm 依赖。

```bash
lake build --wfail ControlLib.LinearSystems.Stability.Discrete.Schur ControlLib.LinearSystems.Stability.Continuous.Hurwitz
lake env lean -DwarningAsError=true MatrixReview.lean
node scripts/replay_matrix.mjs matrix-review.json
node --test scripts/test_matrix.mjs
```

[JSON 重放工具](../scripts/replay_matrix.mjs)只读取矩阵记录，从四个输入重算迹、行列式、判据和结论。数值按行保存为字符串，每项至多 22 个字符，不接受科学计数法。复算一致后，脚本将生成的命题送入 Lean 并检查公理清单。退出码 0 表示 `verified`，1 表示 `mismatch`，2 表示输入无效、依赖或验证出错。旧版记录若缺少迹和行列式，需重新复算再导出。

`verified` 只表示本次谱判断通过。示例旋转矩阵得到 `verified` 和 `stable: false`，表示已证明它不满足严格 Schur 条件。核查单的论文版本、推导、参数来源及作者意图均不在这个证明范围内。

[生成器](../web/matrix.mjs)采用项目锁定的 ControlLib v1.0 中的 [isSchur_fin_two_iff](https://github.com/AnandGokhale/ControlLib/blob/v1.0/ControlLib/LinearSystems/Stability/Discrete/Schur.lean) 和 [isHurwitz_fin_two_iff](https://github.com/AnandGokhale/ControlLib/blob/v1.0/ControlLib/LinearSystems/Stability/Continuous/Hurwitz.lean)。再用 [Mathlib 4.36.0](https://github.com/leanprover-community/mathlib4/tree/v4.36.0) 的 `Matrix.trace_fin_two_of`、`Matrix.det_fin_two_of` 和 `norm_num` 核算具体不等式。
