# 控制理论开发题库

[DEMO-LYAP-001 v1](tasks/DEMO-LYAP-001/v1/task.json) 是基于提交 `93bcf0a` 的首题回归样例。首表列出十道离散稳定性自拟题，第二组为三道全驱系统专题题目，均为 v1 草稿。所有参考证明都在仓库公开，题包只提供模型和待证声明。题目仍待独立复核，仅用于开发和试运行，不计入模型成绩。

| 题卡 | 研究问题 | 复核重点 |
| --- | --- | --- |
| [LCP-001](tasks/LCP-001/v1/task.json) | 标量收缩的统一指数界 | 同一衰减率适用于所有初值，包括系数为零的情形 |
| [LCP-002](tasks/LCP-002/v1/task.json) | 负特征值下的交替发散 | 同一对相邻时刻越过正、负两个阈值 |
| [LCP-003](tasks/LCP-003/v1/task.json) | 反求实现目标闭环的反馈增益 | 正号反馈，对所有状态成立 |
| [LCP-004](tasks/LCP-004/v1/task.json) | 常值偏置下的唯一平衡点 | 固定增益后，每个偏置都要有且仅有一个平衡点 |
| [LCP-005](tasks/LCP-005/v1/task.json) | 含交叉项二次型的正定区间 | 参数端点处的零方向 |
| [LCP-006](tasks/LCP-006/v1/task.json) | 二次型与欧氏长度平方的最优比较常数 | 上下界都要证明必要性，允许不定二次型 |
| [LCP-007](tasks/LCP-007/v1/task.json) | 非幂零三角系统的能量衰减 | 全部初态及时间零点 |
| [LCP-008](tasks/LCP-008/v1/task.json) | 能量收缩推出状态指数界 | 长度非负，速率和比较常数均需开平方 |
| [LCP-009](tasks/LCP-009/v1/task.json) | 首步任意放大与后续几何衰减 | 放大指长度平方，衰减从第一步开始 |
| [LCP-010](tasks/LCP-010/v1/task.json) | 输入无法改变的发散模态 | 输入序列任意，初始坐标之和为正 |

## 全驱系统专题

[全驱系统选题调研与 Lean 预研](notes/FAS.md)梳理段广仁及其合作者的公开研究，附有界噪声下的输出反馈与故障检出判据。以下三道 v1 草稿由本项目自拟，供公开练习。前两题采用标量输入，第三题研究故障诊断环节。均待独立复核。

| 题卡 | 研究问题 | 复核重点 |
| --- | --- | --- |
| [FAS-001](tasks/FAS-001/v1/task.json) | 噪声和限幅下静态输出反馈存在的充要条件 | 同一读数只能给出同一指令，允许误差大于安全半径 |
| [FAS-002](tasks/FAS-002/v1/task.json) | 非线性系统在输出反馈下的多步安全性 | 输入增益依赖读数，局部估计要覆盖全部可能的测量值 |
| [FAS-003](tasks/FAS-003/v1/task.json) | 两路读数具有未知公共偏置时的检出极限 | 两个假设下偏置可以不同，需处理阈值等号 |

在配置好研究台地址的环境中，用 CLI 列出专题并下载第二题。在本地预览时将 `LCP_SITE` 指向本地静态站。

```bash
python scripts/lcp.py task list --area fully-actuated-systems
python scripts/lcp.py task checkout FAS-002 --version 1
```

**复核记录**　[三题本机回执](receipts/FAS-001-003-v1.jsonl)使用可信本地模式。重放时将文末脚本中的 `LCP-{001..010}` 和 `LCP-001-010-v1.jsonl` 分别替换成 `FAS-{001..003}` 和 `FAS-001-003-v1.jsonl`。参考解沿用 Lean 与 Mathlib 4.36.0，模板导入原模型，证明直接使用实数运算和 `linarith`。

## 来源与复用

十题按[工作计划](../WORK_PLAN.md)的五组主题编写，题面和参考证明均由 AI 辅助起草。基准提交为 [`3adc789`](https://github.com/VenusTZZ/LeanControlProofs/tree/3adc789dedd22a60ecbd106ebe58caf65b071be4)。各题可单独求解，汇总试运行结果时需说明下面的关联。

- 所有模板均导入[原模型](../LeanControlProofs/FeedbackModel.lean)。003、004 直接调用 `plant`，007、009、010 使用 `State`。001、002、005、006、008 直接用实数和序列陈述。
- 002、010 的无界性证法沿用[原案例](../LeanControlProofs/StateFeedback.lean)中 `open_unstable` 的思路，调用 [Mathlib 4.36.0](https://github.com/leanprover-community/mathlib4/tree/v4.36.0) 的 `pow_unbounded_of_one_lt`。005、006 研究同一二次型，分别用平方配方和边界方向分析严格正定性与最优界。
- 007、009 使用 `Function.iterate_succ_apply'` 展开迭代。008 直接处理能量与长度序列，用 `Real.sq_sqrt`、`Real.sqrt_le_sqrt` 保留显式常数。需要通用离散稳定性判据时可参考 [ControlLib 集成案例](../LeanControlProofs/ControlLibFeedback.lean)。这十题的参考证明均未调用 ControlLib。
- 题卡列出模板导入的模块，实际使用的引理和策略见各题目录下的 `reference.lean.in`。依赖版本见 [Lake 锁文件](../lake-manifest.json)。

## 导出与求解

以下以首题为例。从可信的仓库根目录运行。需要 Python 3.10 以上、elan 和首次获取依赖的网络连接。

```bash
python3 -m venv .lake/task-env
source .lake/task-env/bin/activate
python -m pip install jsonschema==4.26.0
work=$(mktemp -d)
python scripts/prepare_task.py DEMO-LYAP-001 1 --out "$work/solver"
```

换题时替换题号，为每题使用新目录，并按题卡的 `lean.imports` 调整下方的 Mathlib 缓存模块。把新目录交给解题者。已有目录不会被覆盖。在独立 shell 中进入该目录，或在上面的 shell 中运行以下子命令。

```bash
(
  set -e
  cd "$work/solver"
  unset LEAN_PATH
  sha256sum -c inputs.sha256
  lake resolve-deps
  lake exe cache get Mathlib.Basic.Real.Basic Mathlib.Tactic.Linarith \
    Mathlib.Tactic.NormNum Mathlib.Tactic.Ring
  lake build --wfail LeanControlProofs.FeedbackModel
  lake env lean -DwarningAsError=true Solution.lean
)
```

首次检查应在 `skip` 处报告 `unsolved goals`。只替换 `Solution.lean` 中的 `skip`，保留导入、命名空间和声明，再运行最后一条 Lean 命令。校验和针对初始模板，编辑后会变化。导出包只包含模型模块，需指定上述构建目标。

## 复核与回归

[任务格式](task.schema.json)限定草稿字段。导出器从同一份 JSON 生成 Lean 声明，并逐项核对[输入摘要](tasks/DEMO-LYAP-001/v1/inputs.sha256)。它覆盖题卡、模板、模型、工具链和 Lake 配置及依赖锁。维护者可用以下命令检查差异和重放样例。

```bash
python scripts/prepare_task.py DEMO-LYAP-001 1 --print-lock | diff - research/tasks/DEMO-LYAP-001/v1/inputs.sha256
lake build --wfail
python scripts/test_prepare_task.py -v
```

测试用首题检查重复导出、题面改动和公理清单改动。每个题包都在新目录中复用第三方依赖，验证模板未完成、三个含答案或聚合模块无法导入。随后才将[参考证明体](tasks/DEMO-LYAP-001/v1/reference.lean.in)填入同一声明，编译并核对 `#print axioms`。参考证明体不进入解题包。

复核首题时从[模型](../LeanControlProofs/FeedbackModel.lean)代入反馈律，得到 $F(x)=(2x_2,0)$。取 $(0,1)$ 得 $4\le16q$。反向利用 $V(x)\ge0$ 和 $4x_2^2\le V(x)/4$。命题量化所有实数 $q$，最小因子只针对该能量函数。

工作区隔离仅覆盖默认 Lean 导入路径。拥有主仓库读取权限的进程仍能看到公开答案。摘要依赖可信检出，不能防止同时改写输入和摘要。本机只用[本地验收器](Comparator.md)运行可信样例。外部证明按[证明 PR 流程](../CONTRIBUTING.md)验收。

## 十题比较器回放

在 AArch64、[Lean 4.36.0](https://github.com/leanprover/lean4/releases/tag/v4.36.0) 上，十份参考证明均通过本机比较器。每条[回执](receipts/LCP-001-010-v1.jsonl)记录题号、输入和证明摘要、工具链及判定。这里没有运行独立的模型评测。

以下 Bash 命令仅用于本人已审阅的可信本地参考解。`--trusted-local` 会关闭 Lake 沙箱，切勿用于外部提交。先按上文安装依赖并构建仓库，再从根目录运行。

```bash
(
  set -e
  replay=$(mktemp -d)
  for id in LCP-{001..010}; do
    python scripts/prepare_task.py "$id" 1 --out "$replay/$id"
    sed '$d' "$replay/$id/Solution.lean" > "$replay/$id.lean"
    cat "research/tasks/$id/v1/reference.lean.in" >> "$replay/$id.lean"
    python scripts/check_submission.py "$id" 1 "$replay/$id.lean" --trusted-local >> "$replay/results.jsonl"
  done
  diff -u research/receipts/LCP-001-010-v1.jsonl "$replay/results.jsonl"
)
```
