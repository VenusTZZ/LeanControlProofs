# Task 04 · 本地 Agent 接入与验收

当前目标是让一个没有项目源码的客户端获取首题，在本地反复编译，只把授权提交的证明送到另一进程验收。用户自带模型和推理额度。服务端提供可信题面和验证资源。它不调用模型，也不需要模型 API Key。

本地试点仅支持一位可信操作员。HTTP 服务只监听 `127.0.0.1`，SQLite 记录提交，操作员按提交 ID 单独启动验证进程。客户端、服务和验证进程可以分别退出。服务未运行时，已下载的工作区仍可本地预检。

## 一条命令重放

在仓库根目录，按[首题说明](../research/README.md)准备 Python 3.10+ 虚拟环境、elan 和第三方依赖后运行以下命令。

```bash
source .lake/task-env/bin/activate
lake build --wfail
python scripts/test_lcp.py -v
```

[端到端测试](../scripts/test_lcp.py)在临时目录启动服务、下载客户端、验证客户端摘要，使用独立 Python 进程查询并导出题卡。先确认空模板返回 Lean 的未解决目标，然后由测试程序填入公开参考证明，预检并提交。测试还检查错误凭据、版本冲突、重复提交、重启后查询、可信文件不匹配和改动导入。解题和验收复用第三方缓存。测试结束后停止服务，删除临时数据。这是开发回归，尚未测量模型独立解题能力。

## 手动演练

**操作员**在仓库根目录运行以下命令。保持终端打开。状态目录包含令牌、明文提交和回执，应位于仓库之外。

```bash
source .lake/task-env/bin/activate
state="$HOME/.local/state/leancontrolproofs-pilot"
python scripts/lcp_service.py --state "$state" serve --port 8765
```

启动输出包含端口和客户端 SHA-256。将下面的占位符替换为启动输出里的 `client_sha256`，再交给能访问同一回环地址的 Agent。

```text
Set up LeanControlProofs for me. Fetch http://127.0.0.1:8765/get-started.md
and follow it for DEMO-LYAP-001 v1. The expected client SHA-256 is <client_sha256>.
Work locally for at most 3 attempts. Show me the result before submitting.
```

**参与者**按[接入指南](../get-started.md)操作。已有可信检出的开发者也可以直接运行下面的命令。

```bash
export LCP="$PWD/scripts/lcp.py"
export LCP_PORT=8765
work=$(mktemp -d)
cd "$work"
python3 "$LCP" doctor
python3 "$LCP" task list
python3 "$LCP" task show DEMO-LYAP-001 --version 1
python3 "$LCP" task checkout DEMO-LYAP-001 --version 1
cd DEMO-LYAP-001
python3 "$LCP" check --fetch-cache
```

初次下载会运行工作区的 Lake 配置。只使用可信来源。模板的首次预检应返回退出码 1。修改 `Solution.lean` 的证明体后用 `python3 "$LCP" check` 重试。得到授权后，在同一工作区运行以下命令。

```bash
export LCP_TOKEN_FILE="$HOME/.local/state/leancontrolproofs-pilot/token"
python3 "$LCP" submit
```

**操作员**从回执取得 `submission_id`。在另一终端回到仓库根目录，替换 ID 后运行以下命令。

```bash
source .lake/task-env/bin/activate
state="$HOME/.local/state/leancontrolproofs-pilot"
ID='<submission_id>'
python scripts/lcp_service.py --state "$state" verify "$ID"
```

默认走 Lake 沙箱。本机无法挂载沙箱的 `/proc`，会记录 `environment_error`。仅对操作员自己事先审查的可信本地样例，可以在上述命令后追加 `--trusted-source /absolute/path/to/reviewed.lean`。验证进程会核对文件与已提交源码逐字节一致，再显式关闭沙箱。不要把待审的上传文件本身当作信任依据。此模式能以当前用户权限运行代码。不得用于外部提交。详见[验收边界](../research/Comparator.md)。

**参与者**在客户端终端用同一 ID 查询。

```bash
python3 "$LCP" submission show '<submission_id>'
```

## 协议约定

[OpenAPI 3.1](openapi.json) 描述四个 API 操作。[题卡格式](../research/task.schema.json)和[验收回执](../research/Comparator.md)沿用前两个阶段的定义。服务启动时校验全部题目并载入快照。变更题面后需要重启服务，正式题目需发布新版本。

| 请求 | 结果 |
| --- | --- |
| `GET /get-started.md`、`/lcp.py`、`/openapi.json` | 指南、单文件客户端、接口描述 |
| `GET /api/v1/tasks` | 公开题卡和输入摘要。客户端未指定版本时选最大版本 |
| `GET /api/v1/tasks/{task}/versions/{version}/bundle` | UTF-8 文件映射。客户端校验输入清单并拒绝覆盖已有目录 |
| `POST /api/v1/submissions` | 需要 Bearer 令牌。最多 1 MiB JSON。新提交返回 202，重复提交返回 200，版本冲突返回 409 |
| `GET /api/v1/submissions/{id}` | 需要同一试点令牌。返回当前状态和已有回执 |

提交 ID 是对输入清单的 32 字节 SHA-256 摘要与源码原始字节拼接后再取 SHA-256。仅上传题号、版本、摘要和源码。服务不接受客户端提供的验收结论。验收前会重新读取权威题面并检查摘要。一次只运行一个验证进程。等待或中断时状态为 `queued`，收到回执后变为 `accepted`、`rejected` 或 `environment_error`。环境故障可用原 ID 重试。验证进程写入回执成功并不意味证明通过，应读取 `status`。

客户端默认输出 JSON。成功获取数据、本地通过、已排队或已接受返回 0，预检失败或验收拒绝返回 1，环境或服务故障返回 2。提交时只读取当前目录的 `Solution.lean`。通过预检仍需独立验收，开发回执不能代替同行复核。

## 部署边界

回环试点的共享令牌可访问全部回执，无法区分贡献者。不要暴露到公网。独立设备可通过受控端口转发试验，尚未进行跨设备验证。公开部署前需要按用户授权和归属管理、传输保护、资源限额、隔离验收节点和可靠队列。后续研究台直接读取同一 API。部署地点、域名和服务商均未确定。
