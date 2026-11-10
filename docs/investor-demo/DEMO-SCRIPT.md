# EAOS 投资人演示脚本

**建议时长：6–8 分钟**  
**账号：Owner**  
**环境：Local Agent Registry Tenant**  
**Runtime：deterministic / deterministic-echo（不是外部大模型推理）**

## 0:00–1:30 — Operations Overview

打开：

```text
http://127.0.0.1:5173/
```

说明顺序：

1. **Total Agents** — 当前 Tenant 的 Agent 总数，不是第一页数量。
2. **Active Agents** — 当前 Active 生命周期状态。
3. **Total Runs** — 7 天滚动窗口内的执行量。
4. **Success Rate** — `Succeeded / (Succeeded + Failed)`；排队和运行中不计入分母。
5. **Failed Runs** — 包含 Unknown Outcome 和 Before Dispatch Interrupted。
6. **Unknown Outcome** — 结果无法确认，需要人工核查；不是普通失败。
7. **Execution Trend** — 服务端 UTC 日桶；空日期保留为 0。
8. 点击 **Inspect Global Runs** 或 **Global Runs** 导航。

讲解重点：

> 这些数字来自 Tenant-scoped Operations Summary API，而不是前端拼第一页。`Platform Healthy`
> 只表示基础设施 readiness，不代表执行结果健康。

## 1:30–2:30 — Agent Registry

打开 **Agents**。

展示：

- 真实 Agent 列表；
- Search、State、Risk、Agent Type 筛选；
- New agent 入口；
- Risk / Revision / Updated 信息。

说明：

> 生命周期和创建权限由当前 Tenant role 控制；当前 Owner 可以执行完整流程。

## 2:30–4:30 — Create Agent and Lifecycle

点击 **New agent**，创建一个新的、有业务意义的 Agent：

```text
Name:
Supplier Risk Review Agent

Description:
Reviews supplier risk signals and produces structured recommendations for
procurement review. It does not independently approve payments or modify
supplier records.

Agent Type:
Workflow

Risk Level:
Medium
```

创建后：

1. 说明页面显示 **Draft** 和 **Revision 1**。
2. 展示 **Created by**。
3. 点击 **Lifecycle Evidence**，展示 `created` 事件。
4. 点击 **Activate** → **Active / Revision 2**。
5. 回到 **Lifecycle Evidence**，展示 `activated`。
6. 点击 **Disable** → **Disabled / Revision 3**。
7. 展示 `disabled` 事件。
8. 点击 **Activate** → **Active / Revision 4**（执行前需要 Active）。

讲解重点：

> 生命周期不是前端假状态；后端执行 If-Match revision 校验并追加 append-only lifecycle event。
> 这里的证据是 Agent lifecycle evidence，不是完整合规审计。

## 4:30–5:30 — Runtime Execution

在 Agent Detail 点击 **Execute**。

输入：

```text
Review supplier risk signals and produce a deterministic procurement recommendation.
```

点击 **Run execution**，等待 **Run result / Succeeded**。

记录并展示：

- Run ID；
- Revision 4；
- Provider `deterministic`；
- Model `deterministic-echo`；
- Input / Output；
- Duration。

讲解重点：

> 这是一次真实的 API 执行，使用 EAOS 自带的 deterministic runtime。它用于可重复演示，
> 不是付费外部大模型调用。

## 5:30–6:30 — Global Runs

打开 **Runs & Traces**，按刚刚的 Agent 过滤。

展示：

- 对应 Run 存在；
- Status Succeeded；
- Created / Started；
- Duration；
- 点击 Run 进入 Run detail。

核对：

- Run detail 的 Run ID 与 Agent Detail 一致；
- Agent ID 一致；
- Revision 一致。

## 6:30–8:00 — Unknown Outcome Risk Handling

打开一个已有的 Unknown Outcome Run detail，说明：

- 状态为 Failed；
- error code 为 `execution_interrupted_outcome_unknown`；
- 外部系统可能已收到请求，但 EAOS 无法确认结果；
- 展示“执行结果未知”风险提示。

如果从 Agent Detail 发起新执行：

1. 点击 **Execute**；
2. 点击 **Run execution**；
3. 显示 **Previous execution outcome is unknown** 确认框；
4. 说明不会自动重试；
5. 点击 **Cancel** 结束，不创建新执行。

不要点击 **Execute anyway**，除非演示者明确希望展示受控确认路径。

## 结束句

> EAOS 当前已经打通 Agent 注册、生命周期治理、确定性执行、全局执行追踪和未知结果安全处理。
>  Approval、Compliance Audit 与高级 Policy Binding 仍明确标为 Deferred，没有被包装成已实现能力。
