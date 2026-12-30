# 首题本地验收

`DEMO-LYAP-001` v1 仍处于开发阶段。以下命令仅供维护者在可信检出中使用。当前没有开放外部提交服务。

## 核对一份提交

按[首题说明](README.md)创建 Python 环境并导出工作区。回到仓库根目录，在同一 shell 运行以下命令。

```bash
source .lake/task-env/bin/activate
python scripts/check_submission.py DEMO-LYAP-001 1 "$work/solver/Solution.lean"
```

默认请求 Lake 的 `bubblewrap` 沙箱，首次运行可能需要下载依赖。沙箱失败时停止。本机 Ubuntu 22.04 ARM64 上 `bwrap` 无权挂载 `/proc`，该命令返回[环境故障回执](receipts/DEMO-LYAP-001-v1-sandbox.json)，退出码 2。仅在已审查的本地样例上可显式追加 `--trusted-local`。该模式禁用 Lake 沙箱，使用本仓库的第三方依赖缓存，Lean 代码拥有运行者权限。两种模式都没有设置资源配额。

[验收脚本](../scripts/check_submission.py)只读取提交方的一份 Lean 源文件。在新目录中从可信题卡重建模型、依赖锁和声明，核对输入摘要。保留模板开头到 `open` 命令后的空行，额外导入或修改这段文字会被拒绝。

脚本分别构建 `LeanControlProofs.Challenge` 与 `LeanControlProofs.Solution`。比较器需要题面是可导出的定理，因此临时题面用占位符承载目标类型。它不导入参考解，提交不能依赖该占位符。Lake 比较目标和相关定义，沿证明依赖检查题卡列出的公理，再用 Lean 默认内核重放提交的导出结果。检查范围是目标定理及其依赖，未引用的声明不在此范围内。

## 阅读回执

标准输出为一行 JSON。`inputs_sha256` 对应可信输入清单文件的摘要，`submission_sha256` 对应提交的原始字节。回执另含题号、版本、工具链、模式、判定原因和诊断。准备阶段失败时可能缺少摘要。

| 退出码 | status | 处理方式 |
| --- | --- | --- |
| 0 | `accepted` | 核对 `mode`。本地通过仅记录为开发结果 |
| 1 | `rejected` | 按 `reason` 检查命题、证明、公理或模板开头 |
| 2 | `environment_error` | 排查依赖、工具链、沙箱或未识别的比较器错误，不计作数学失败 |

Lean 4.36 的比较器对构建故障和证明拒绝都可能返回 1。脚本只把已识别的提交错误记为拒绝。工具链升级时需重跑以下样例核对诊断格式。

## 本地重放

```bash
lake build --wfail
python scripts/test_prepare_task.py -v
python scripts/test_check_submission.py -v > /tmp/lyap-receipts.jsonl
```

[回归脚本](../scripts/test_check_submission.py)构造可信样例并显式选择 `trusted_local`。每个样例单独运行验收命令并断言回执及退出码。可与[本机记录](receipts/DEMO-LYAP-001-v1.jsonl)逐行比对。负例中的占位证明和额外公理只用于验证拒绝路径。

| 样例 | 预期原因 |
| --- | --- |
| 参考证明 | `verified` |
| 结论替换为 True、增加 False 前提 | 均能编译，均为 `statement_mismatch` |
| 通过辅助定理引入占位证明、使用新增公理 | 均为 `forbidden_axiom` |
| 原始空模板 | `proof_error` |
| 目标定理改名 | `missing_theorem` |
| 用同名公理代替定理 | `wrong_declaration` |
| 增加导入 | `header_mismatch` |
| 缺少依赖缓存 | `missing_dependencies` |
