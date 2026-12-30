# 首题开发工作区

[DEMO-LYAP-001 v1](tasks/DEMO-LYAP-001/v1/task.json) 是公开的回归样例，基于提交 `93bcf0a` 的二维案例。它仍是草稿，待独立复核，不计入模型成绩。

## 导出与求解

从可信的仓库根目录运行。需要 Python 3.10 以上、elan 和首次获取依赖的网络连接。

```bash
python3 -m venv .lake/task-env
source .lake/task-env/bin/activate
python -m pip install jsonschema==4.26.0
work=$(mktemp -d)
python scripts/prepare_task.py DEMO-LYAP-001 1 --out "$work/solver"
```

把新目录交给解题者。已有目录不会被覆盖。在独立 shell 中进入该目录，或在上面的 shell 中运行以下子命令。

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

测试复用仓库的第三方依赖，检查重复导出、题面改动、公理清单改动、未完成模板和三个不可导入的模块。随后才将[参考证明体](tasks/DEMO-LYAP-001/v1/reference.lean.in)填入同一声明，编译并核对 `#print axioms`。参考证明体不进入解题包。

复核时从[模型](../LeanControlProofs/FeedbackModel.lean)代入反馈律，得到 $F(x)=(2x_2,0)$。取 $(0,1)$ 得 $4\le16q$。反向利用 $V(x)\ge0$ 和 $4x_2^2\le V(x)/4$。命题量化所有实数 $q$，最小因子只针对该能量函数。

工作区隔离仅覆盖默认 Lean 导入路径。拥有主仓库读取权限的进程仍能看到公开答案。摘要依赖可信检出，不能防止同时改写输入和摘要。当前只运行可信本地样例。[本地验收器](Comparator.md)可核对提交，外部代码执行与正式评测尚未开放。
