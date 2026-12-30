# ControlLib v1.0 在 ARM64 上的集成验证

本次验证用同一个二维系统回答两个问题。ControlLib 能否直接描述状态反馈并应用离散 Lyapunov 判据？改用库里的轨迹接口后，能否保留原案例的欧氏范数估计？

## 版本与范围

在 Ubuntu 22.04 的鲲鹏 920（AArch64）主机上使用 Lean 4.36.0。项目的 [Lake 配置](../lakefile.toml) 引用 [ControlLib v1.0](https://github.com/AnandGokhale/ControlLib/tree/v1.0)，[依赖清单](../lake-manifest.json) 锁定到 `b5fe937c4567cb14158a81745835f759756aa9a2`。两边的 Mathlib 都是 v4.36.0，提交为 `fc4f59e577feb1a4956671bc04ac18aaaf8cd842`。集成前已有的依赖均保持原提交。

日常构建仅导入本案例需要的 ControlLib 模块。验证上游全库时，在单独的 v1.0 源码目录运行 `lake build --wfail ControlLib`。两次构建使用相同版本的 Mathlib 预编译缓存。上游全库通过构建，235 个源模块全部生成了对应的 .olean 文件。项目日常构建只编译其中 5 个模块。

## 复用清单

| 需求 | 复用的接口 | 本项目负责的部分 |
| --- | --- | --- |
| 离散线性系统 | [DiscreteLTI](https://github.com/AnandGokhale/ControlLib/blob/v1.0/ControlLib/LinearSystems/Discrete.lean#L203-L211) | 指定二维状态、标量输入、全状态输出和矩阵参数 |
| 状态反馈 | [stateFeedback 和 zeroInput](https://github.com/AnandGokhale/ControlLib/blob/v1.0/ControlLib/LinearSystems/Discrete.lean#L298-L346) | 指定增益，证明矩阵更新与原坐标更新一致 |
| 全局指数稳定 | [globallyExponentiallyStable_of_lyapunov](https://github.com/AnandGokhale/ControlLib/blob/v1.0/ControlLib/Stability/Discrete/LyapunovTheorems.lean#L865-L872) | 给出能量函数、最大范数界和单步衰减证据 |
| 任意起始时刻的轨迹 | [IsTrajectoryOn.eq_iterate](https://github.com/AnandGokhale/ControlLib/blob/v1.0/ControlLib/Systems/Discrete.lean#L415-L421) 和 Mathlib 的 `Function.Semiconj.iterate_right` | 把轨迹转换为坐标迭代，沿用原有欧氏估计 |
| 最优单步能量因子 | [原案例](../LeanControlProofs/StateFeedback.lean) 的 `energy_step`、`factor_minimal` | 证明指定二次型的最优因子为 $1/4$。一般稳定性判据不提供最优性结论 |

## 为什么保留两种范数的证明

[集成案例](../LeanControlProofs/ControlLibFeedback.lean)使用 $u=Kx+v$，其中 $K=(-2,2)$，闭环外部输入 $v=0$。先施加反馈再置零，保留状态反馈作用。`feedback_step` 证明对所有状态和时间，矩阵更新在坐标转换后恰好是 $F(x)=(2x_2,0)$。

对 $V(x)=x_1^2+16x_2^2$，ControlLib 状态类型 `Fin 2 → ℝ` 的默认范数取两个分量绝对值的最大值。由此得到

$$
\|x\|_\infty^2 \le V(x) \le 17\|x\|_\infty^2.
$$

取 $x=(1,1)$ 就能看出原欧氏上界中的常数 16 在这里不够。由 $V(F(x))\le V(x)/4$ 得 $\Delta V\le-3V/4$，所以判据的参数为 $c_1=1,c_2=17,p=2,c_3=3/4$。`controlled_stable` 直接使用库定理证明原点全局指数稳定。

原案例的 $\|x\|_2$ 是欧氏长度。`trajectory_bound` 单独证明对任意起始时刻 $k_0$、满足闭环递推的轨迹和任意自然数 $n$，都有

$$
\|x(k_0+n)\|_2 \le 4(1/2)^n\|x(k_0)\|_2.
$$

复用后，通用稳定性结论只需提供判据的前提，额外工作集中在坐标转换和范数比较。原证明保留了更具体的常数和最优性信息。两个文件分别为 122 和 84 行，后者依赖前者，不能据此推算独立证明的代码节省比例。

## 对后续任务的影响

- 题面应明确状态类型、范数、输入约定及目标是存在性、指定数值界还是最优性。把三种目标拆开验收。
- 发布独立证明题前，将公开定义与参考证明分离。当前两个模块都能导入已解结果，只适合开发回归。
- 优先使用窄范围的模块导入。若只要求证明全局指数稳定，可以直接用库判据，避免重写轨迹归纳。

## 本地验证记录

在项目目录完成验证后，按 [README](../README.md) 的依赖、构建和公理检查步骤，在没有 `.lake` 的新目录复现。新目录重新拉取了全部 17 个锁定依赖，复用了本机的 Mathlib 下载缓存。对两份工作区逐一核对 Git 提交，检查结果相同。

| 检查 | 结果 |
| --- | --- |
| 在上游 v1.0 目录运行 `lake build --wfail ControlLib` | 通过，7,951 个 Lake 构建任务，包含依赖和缓存命中 |
| 在上游目录运行 `lake env lean tests/Chetaev.lean` | 通过，两个回归结论只依赖 Lean 三项标准公理 |
| `lake build --wfail` | 两个目录均构建通过 |
| `lake env lean checks/Axioms.lean` | 两次输出逐字一致。原有 11 个声明和新增 3 个声明仅依赖 `propext`、`Classical.choice`、`Quot.sound` |
| `lake env lean -DwarningAsError=true` 逐文件检查 | 两个证明文件均通过 |
| `lake env leanchecker -v` 逐模块重放 | `LeanControlProofs.StateFeedback` 和 `LeanControlProofs.ControlLibFeedback` 分别通过 |

在临时副本中单独做两项负向测试。将反馈增益从 $(-2,2)$ 改为 $(-2,3)$ 后，`feedback_step` 无法证明。将最大范数上界的 17 改为 16 后，`max_bounds` 的上界无法证明。两者都在预期位置报错。它们检验了本例的证明对参数改动的敏感性，未测试外部提交的命题一致性。

### 整包重放与隔离限制

对可信的本地工程，使用 `lake env leanchecker -v --fresh LeanControlProofs` 从空环境重放聚合模块及其传递依赖。本次约 8 分 56 秒，退出码 0。这里的范围是项目实际导入的模块，不包括其余未导入的 ControlLib 模块。

默认的 `lake env leanchecker -v LeanControlProofs` 在本机退出码为 139。集成前已复现，GDB 栈显示在导入模块过程中发生段错误，涉及 `Lean.findOLean` 和 `lean_name_eq`。集成后仍可复现，具体原因未确定。

`lake check` 在依赖解析阶段因 bubblewrap 不能挂载 `/proc` 而退出。上述本地结果不构成对外部提交的隔离验收，也不代替数学语义复核。
