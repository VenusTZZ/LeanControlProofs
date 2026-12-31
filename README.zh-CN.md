# LeanControlProofs

**项目网站** · <https://leancontrolproofs.tzz1601677496.workers.dev/>

[English](README.md) · **简体中文** · [贡献指南](CONTRIBUTING.md)

LeanControlProofs 是一个用 Lean 4 形式化控制理论的开源项目。研究者提出问题，贡献者可以自己证明，也可以和 AI Agent 一起求解。GitHub Actions 会根据固定的定理声明验收证明。

**当前进度** · 已开放一道状态反馈开发样例，尚待独立数学复核。[计划中的评测](WORK_PLAN.md)尚未发布模型成绩。

## 试试第一题

**一个稳定系统，能让状态的欧氏长度在一步之内翻倍吗？** 考虑下面的闭环映射和加权能量函数。

$$
F(x_1,x_2)=(2x_2,0), \qquad V(x_1,x_2)=x_1^2+16x_2^2.
$$

从 $(0,1)$ 出发，系统先到 $(2,0)$，再到 $(0,0)$。第一步的欧氏长度翻倍，加权能量却从 16 降到 4。[DEMO-LYAP-001 v1](https://leancontrolproofs.tzz1601677496.workers.dev/problems/DEMO-LYAP-001/v1/) 要求找出最小的实数 $q$，使每个状态 $x$ 都满足 $V(F(x)) \le qV(x)$。

### 和自己的 Agent 一起求解

1. 打开[公开研究台](https://leancontrolproofs.tzz1601677496.workers.dev)，点击 **复制 Agent 提示词**，粘贴给编程助手。提示词包含题目版本和 CLI 校验值。
2. Agent 按[接入指南](web/get-started.md)在本机使用 Python 3.10+、Lean 和 Lake，消耗你自己的模型额度，最多尝试三次。模型凭据留在本地。
3. 本地预检通过后，审阅 [`pr prepare` 生成的证明和草稿](docs/Pages.md#生成本地贡献包)。是否发布由你决定。提交时只新增一个 `.lean` 文件，将 `PR.md` 的内容用作 PR 正文。

也可以[手动导出题包](research/README.md)，只修改 `Solution.lean` 中的证明体。

[另外十道开发题](research/README.md)涵盖离散动力学、状态反馈、二次型、Lyapunov 估计与反例。每题都有 Lean 声明和公开参考证明，均待独立复核。

[全驱系统专题](research/README.md#全驱系统专题)另有三道草稿，研究含噪输出反馈、非线性闭环安全性和故障检出极限。

<details>
<summary>查看最优界和 Lean 证明</summary>

最小因子是 $1/4$。因为 $V(F(x))=4x_2^2 \le V(x)/4$，且在 $(0,1)$ 处取等号。[首份贡献证明](proofs/DEMO-LYAP-001/v1/agent-energy-bound.lean)给出了充分性和必要性。[完整稳定性证明](LeanControlProofs/StateFeedback.lean)进一步推导出 $\lVert x_k\rVert_2 \le 4(1/2)^k\lVert x_0\rVert_2$。

</details>

## 如何验收证明

[GitHub 工作流](.github/workflows/proof.yml)从目标分支的基准提交读取题面和验收器。证明 PR 只允许新增一个证明文件。工作流在沙箱中运行 [Lake comparator](research/Comparator.md)，拒绝篡改命题或使用未经批准公理的证明。数学含义、引用和成果归属由人工复核。

<details>
<summary>在本地构建案例并重放证明</summary>

安装 [elan](https://github.com/leanprover/elan)，确保 `lake` 在 PATH 中。在仓库根目录运行以下命令，首次运行会下载锁定的工具链和依赖。

```bash
lake env lean --version
lake resolve-deps
lake exe cache get \
  Mathlib.Analysis.SpecialFunctions.Pow.Real Mathlib.Analysis.SpecificLimits.Normed \
  Mathlib.Topology.MetricSpace.ProperSpace Mathlib.Analysis.Normed.Group.Uniform \
  Mathlib.LinearAlgebra.Matrix.Notation Mathlib.Tactic.FinCases \
  Mathlib.Tactic.Linarith Mathlib.Tactic.NormNum \
  Mathlib.Tactic.Positivity Mathlib.Tactic.Ring
lake build --wfail
lake env lean checks/Axioms.lean
lake env leanchecker -v LeanControlProofs.StateFeedback
lake env leanchecker -v LeanControlProofs.ControlLibFeedback
```

最后三条命令列出公理依赖并重放两个 Lean 模块。详见 [ControlLib 集成与验证记录](docs/ControlLib.md)。

</details>

## 参考工作与开源依赖

[题卡](research/tasks/DEMO-LYAP-001/v1/task.json)将[二维状态反馈模型](LeanControlProofs/FeedbackModel.lean)标为项目自拟样例。请在[贡献说明](CONTRIBUTING.md#引用与复用)中列出借鉴的工作和实际使用的库。

- [Lean 4 与 Lake v4.36.0](https://github.com/leanprover/lean4/tree/v4.36.0) 提供证明内核、构建系统和比较器。
- The mathlib Community. [*The Lean Mathematical Library*](https://doi.org/10.1145/3372885.3373824). CPP 2020。首份贡献证明使用了 [Mathlib v4.36.0](https://github.com/leanprover-community/mathlib4/tree/v4.36.0) 的 `sq_nonneg`、`mul_le_mul_of_nonneg_right`、`norm_num` 和 `linarith`。
- Anand Gokhale、George J. Pappas 和 Francesco Bullo. [*ControlLib: A Formal Library for Control Theory in Lean 4*](https://github.com/AnandGokhale/ControlLib/tree/v1.0). 2026，v1.0.0。[集成案例](LeanControlProofs/ControlLibFeedback.lean)复用了离散系统、状态反馈和 Lyapunov 判据。首份贡献证明没有直接导入 ControlLib。
- [jsonschema 4.26.0](https://github.com/python-jsonschema/jsonschema/tree/v4.26.0) 在[导出题包](scripts/prepare_task.py)时校验题卡。

[依赖锁定清单](lake-manifest.json) · [本地试点 API](protocol/README.md) · [项目治理](GOVERNANCE.md) · [Apache License 2.0](LICENSE)
