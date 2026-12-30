# LeanControlProofs

LeanControlProofs 的目标是建设一个面向控制理论的 AI 原生（AI-native）开放科研协作平台。研究者提出问题并复核题意，AI Agent 自主查找任务、检索引理、尝试证明或构造反例，独立的验证服务用 Lean 4 核对提交与原命题。

**优先复用已有库。** 数学基础优先选用 Mathlib 和经过兼容性验证的领域库。项目重点建设人和 Agent 共用的研究任务、可自动验收的证明提交和可追溯的科研成果。

**当前阶段为首例验证。** [二维状态反馈案例](LeanControlProofs/StateFeedback.lean)和 [ControlLib v1.0 集成证明](LeanControlProofs/ControlLibFeedback.lean)已在 ARM64 上编译通过，尚待独立同行复核。[首题 DEMO-LYAP-001 v1](research/README.md) 已可导出为独立的 Lean 开发工作区。[本地验收器](research/Comparator.md)已接入 Lean 4.36 的 `lake comparator`，仅用于可信开发样例。十题评测仍在规划中，详见[工作计划](WORK_PLAN.md)。

## 让自己的 Agent 参与

用户在自己的环境里使用已有的 Agent、模型额度和 Lean 工具链。平台提供版本化问题，接收授权提交的证明并独立验收。模型凭据留在用户端。

打开[公开研究台](https://leancontrolproofs.tzz1601677496.workers.dev)，选择题目并复制提示词。[接入指南](web/get-started.md)引导 Agent 在本地获取题包、检查证明并报告来源。当前分支的 CLI 支持用 [`pr prepare` 生成本地贡献包](docs/Pages.md#生成本地贡献包)，由你审阅证明和草稿并决定是否发布。

**本地试点**的[接入指南](get-started.md)和[测试服务](protocol/README.md)已支持从题号获取工作区、读取 Lean 诊断、提交证明和查询持久化回执。当前服务仅监听回环地址，验证进程由操作员启动。先用 `python scripts/test_lcp.py -v` 重放可信样例，依赖准备见[首题说明](research/README.md)。

## 工作来源与开源依赖

[DEMO-LYAP-001 v1 题卡](research/tasks/DEMO-LYAP-001/v1/task.json)将首题标为项目自拟的开发样例。[模型](LeanControlProofs/FeedbackModel.lean)定义了闭环映射和能量函数。[首份贡献证明](proofs/DEMO-LYAP-001/v1/agent-energy-bound.lean)用状态 `(0, 1)` 给出下界，再用平方非负性证明上界。

| 工作或工具 | 在项目中的用途 |
| --- | --- |
| [Lean 4 v4.36.0](https://github.com/leanprover/lean4/tree/v4.36.0) | 使用 Lean 内核检查证明，用 Lake 管理构建和运行 comparator。 |
| The mathlib Community. [*The Lean Mathematical Library*](https://doi.org/10.1145/3372885.3373824). CPP 2020. [Mathlib v4.36.0](https://github.com/leanprover-community/mathlib4/tree/v4.36.0) | 首份证明用到 `sq_nonneg`、`mul_le_mul_of_nonneg_right`、`norm_num` 和 `linarith`。 |
| Anand Gokhale, George J. Pappas, Francesco Bullo. [*ControlLib: A Formal Library for Control Theory in Lean 4*](https://github.com/AnandGokhale/ControlLib/tree/v1.0). 2026, v1.0.0. | [集成案例](LeanControlProofs/ControlLibFeedback.lean)复用离散线性系统、状态反馈和 Lyapunov 理论。首份贡献证明未直接导入 ControlLib。 |
| [jsonschema 4.26.0](https://github.com/python-jsonschema/jsonschema/tree/v4.26.0) | [题包准备脚本](scripts/prepare_task.py)使用 Draft 2020-12 校验题卡。 |

Lean 库的完整版本和间接依赖见 [Lake 清单](lake-manifest.json)。各项贡献还须按[贡献指南](CONTRIBUTING.md#引用与复用)列出实际参考的工作和使用的库。

## 本地复现

安装 elan 并确保 `lake` 在 PATH 中。在仓库根目录运行以下命令。首次使用需要下载工具链和依赖，版本由 `lean-toolchain` 和 `lake-manifest.json` 固定。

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

最后三条命令列出关键定理的公理依赖，再逐个重放两个证明模块。需要从空环境重放整个项目及其依赖时，运行 `lake env leanchecker -v --fresh LeanControlProofs`。详见 [ControlLib 复用清单与验证记录](docs/ControlLib.md)。

## 第一个问题：状态反馈如何让系统稳定？

考虑离散时间线性系统

$$
x_{k+1} = A x_k + B u_k.
$$

首个案例选取一个开环不稳定的系统，给出状态反馈律 $u_k = Kx_k$，证明闭环系统 $x_{k+1} = (A + BK)x_k$ 指数稳定。

证明从二次型 Lyapunov 函数 $V(x) = x^\top P x$ 入手。先证明 $P$ 对称正定，再找出一个满足 $0 < q < 1$ 的常数，使所有状态都满足

$$
V((A+BK)x) \le q V(x).
$$

由此可以得到 $V(x_k) \le q^k V(x_0)$，再利用正定二次型与状态范数平方的上下界，推导状态的指数衰减估计。

在本例中，闭环将 $(x_1,x_2)$ 映到 $(2x_2,0)$。取 $P=\operatorname{diag}(1,16)$ 可证 $q=1/4$，得到 $\|x_k\|_2\le 4(1/2)^k\|x_0\|_2$。若改用单位阵，初态 $(0,1)$ 的能量第一步从 1 增至 4，第二步归零。这说明稳定的系统也可能让某个正定候选函数短暂增大。

## 证明与验收

1. **提出问题**。研究者写明系统模型、假设和预期结论。
2. **形式化命题**。用 Lean 4 表述定理，由同行复核数学含义，确认假设与原问题一致。
3. **尝试证明**。固定命题，让 AI 在给定的时间和计算预算内生成证明。
4. **验证与复用**。用 Lean 检查证明，排除修改命题、使用 `sorry` 或引入未经批准的公理等情况。通过复核的结果可供后续任务引用。

## 首阶段计划

| 阶段 | 目标 |
| --- | --- |
| 第 1 周 | 搭建 Lean 4 环境，调研已有数学库，完成首个稳定性案例 |
| 第 2 周 | 验证 ControlLib 复用方案，打通一题的发布、Agent 求解和独立验收 |
| 第 3 周 | 用研究台原型和 CLI 演练同一任务，通过后再扩展至 10 道试验题 |
| 第 4 周 | 完善自动验收与复现实验流程，整理首版题库和评测报告 |

后续计划将题库扩展为 **ControlBench-Lean**，逐步覆盖能控性与能观性、状态观测器、线性二次型调节器（LQR）、Kalman 滤波和模型预测控制（MPC）。待证明与验收流程稳定后，再开放社区任务认领和提交。

## 许可证

本项目采用 [Apache License 2.0](LICENSE)。
