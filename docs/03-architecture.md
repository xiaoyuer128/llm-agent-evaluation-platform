# 03 系统架构

**v1.1 路线细化 · 待人工审查。** 主线 `ba36e8a` 已有工作空间隔离、账号与成员授权、数据集版本、Fake 配置与确定性评分。P1-03 的浏览器工作台已在分支实现，尚待验收合并。下图是目标架构，交付顺序见[任务清单](10-implementation-tasks.md)。

## 目标架构

```mermaid
flowchart LR
    U["研发、QA、发布审批"] --> C["Caddy 同源 · P1-04 / 正式 HTTPS · P5"]
    C --> W["Vue 3 · P1-03 起"]
    C --> A["FastAPI · P1 至 P4"]
    A --> D[("PostgreSQL 17 · 事务、状态、证据")]
    A --> W1["Run 快照 · P2-04"]
    W1 --> W
    A <--> R[("Redis · Broker · P2-02b / 缓存与进度提示 · P2-08")]
    D --> X["Dispatcher · 发件箱、恢复、投影 · P2-02b 起"]
    X --> R
    R --> Y["Celery Worker · 样本任务 P2-02b / 报告任务 P3-03a"]
    Y --> D
    Y --> L["受控候选模型 · P2"]
    Y --> J["独立 Judge 限额 · P3-01"]
    Y --> G["LangGraph 与只读 Tool Registry · P4"]
    A --> T["SSE 进度快照 · P2-08"]
    T --> W
    CI["发布流水线 · P3-03b"] -->|"只读指定报告"| C
```

| 边界 | 职责 |
| --- | --- |
| 浏览器 P1–P4 | Quick/Advanced 编辑、URL 状态、部分加载与同源请求；缓存键含工作空间，切换空间取消在途请求 |
| API P1–P4 | 认证授权、校验、轻量聚合读取、事务命令和 SSE；评测调用只在 Worker |
| PostgreSQL P1–P4 | 版本化配置、运行事实、持久事务、证据与发布决定。API 返回只读模型 |
| Dispatcher P2–P3 | 事务发件箱、恢复扫描、有界聚合投影、报表任务唤醒 |
| Worker P2–P4 | 领取执行项、调用适配器、写用量和证据。Agent 工具与 Judge 分阶段约束 |
| 运维 P5 | 版本化镜像、备份恢复、监控、TLS 与权限检查 |

## 核心用户流程

```mermaid
flowchart LR
    A["登录并选择工作空间"] --> B["导入并发布数据集"]
    B --> C["Quick · 单模型、单次、规则模板"]
    C --> D["估算与确认预算后提交"]
    D --> E["真实 Run · 进度、得分、失败证据和用量"]
    E --> F["固定数据与规则，改动模型或 Prompt 再跑"]
    F --> G["P2-07 · 逐条对照基线与候选"]
    P["正式评审前登记基线、变更与政策版本"] -.-> F
    G --> I["P3-03a · 全量配对与规则报告"]
    P --> I
    I --> J["P3-03b · 按需独立复核，CI 只读决策"]
    G --> H["P3-04 · 失败脱敏并加入新草稿"]
    H --> K["审核发布新数据版本，重新跑两侧"]
    K --> G
```

## 从首次真实调用到发布判断

| 验收点 | 调用链与边界 |
| --- | --- |
| 准备工作 | P1-03 登录、选择空间与导入发布；P1-04 同源部署与 CI 可和 P2-01 受控凭据、价格、Prompt 及规则 Profile 并行。P2-02a 固定 Run 与 Manifest；P2-02b 接入部署环境验证 Fake 调度及故障恢复。 |
| P2-06 首次真实闭环 | P2-03 的 `POST /api/v1/runs:estimate` 只估算，不调用模型、不预留。P2-05 用同一组版本引用提交 `POST /api/v1/runs`，Worker 在出站前重新校验并预留。P2-04 的 GET 接口支持轮询、详情和 Manifest。真实验收使用获批的 10 条合成售后工单与 `exact_match`，前置 stub 和 Fake 分开报告。 |
| P2-07 回归定位 | 读取同空间两个终态 Run 的目标与 Manifest，按 `case_key × repeat_no` 对齐。展示两侧状态、硬规则及分差，保留缺项、技术失败、有效零分和未知费用的区别。对比页不依据标签推断政策结论。 |
| P3-03a/b 发布判断 | 报告服务按冻结政策重新计算，不采信 UI 筛选后的样本。先以规则覆盖关键案例退化，再按政策独立复核。CI 从受控清单核对预期报告与政策，仅读取匹配且就绪的有效决策。要求 Judge 的政策在没有可信校准时阻断。 |
| P3-04 失败沉淀 | 来源 RunItem、用户确认的脱敏用例和草稿写入同一事务，旧证据和已发布版本不变。新版本改变 checksum 后重新运行基线和候选，生成新报告并按政策重新复核。 |

上述路径不要求先交付 P1-05 完整管理页、P2-08 Advanced、Overview、SSE 或 P3-01/02 的 Judge。P4 以受控夹具验证业务终态，并检查契约中必要的工具限制；不对生产环境执行写操作。

首次 10 条只验真实链路。进入正式发布评审前另选业务认可的数据和政策。受保护的发布流程先登记变更、基线与政策，取得候选后再核对两侧 Run/Target、Manifest 摘要及报告 ID。CI 只读已绑定的报告，具体判据见 [发布复核](07-evaluation-design.md#p3-03b-独立复核和-ci)。

## 执行与事实源

1. API 以工作空间、主体和幂等键锁定业务请求；在一个短事务校验资产归属、发布状态和版本，分配 Run、Target、Item、Manifest、初始汇总和 Outbox 后返回 202。批量写入 1,000 项上限。模型、预算、错误分类和证据版本见 [AI 评测](07-evaluation-design.md)。
2. Dispatcher 按到期时间领取发件箱，提交发布租约后向 Redis 发消息。消息携带 `workspace_id/run_item_id/dispatch_seq`。写回前比对发布令牌。Redis 不可用时持久化积压，可提交 Run，UI 显示延迟。
3. Worker 短事务按 Run → Item 顺序领取，核对状态、到期时间和 dispatch_seq，生成新租约与 Attempt。外部调用前按相同顺序核验租约并预留预算。P2 调用候选后复用纯 Python 规则评分；P3-01 选择 Judge 时，按候选→Judge 顺序运行同一项，独立限额，Judge 重试复用已提交候选工件。
4. Worker 按剩余任务时限缩短每次出站的总时限。候选、Judge、格式修复或 Agent 多步累计将触及软超时时，先提交可复用的工件及阶段进度，再按业务尝试上限进入重试或技术失败。收尾时使用 PostgreSQL 锁后时间、令牌和当前派发序号条件更新，工件、最终结果、尝试与计数事务一致。恢复扫描处理失联、Redis 数据丢失、派发超限和取消。
5. Worker 丢失后旧结果不得写回。对外部调用崩溃窗口只承诺库内逻辑结果唯一，供应商可能已处理或计费。若支持，携带稳定请求标识。未结算用量保留预留，并标记 unknown。Celery ACK 参数见 [技术选型](02-tech-stack.md#p2-celery-参数起点)。

| 对象 | 状态和转换 |
| --- | --- |
| Run | `queued → running → succeeded / partial_failed / failed`；若接受取消，`queued/running → cancel_requested → cancelled`。全部成功、部分成功、无成功分别对应三个普通终态 |
| Item | `queued → running → succeeded / failed`；暂态失败 `running → retry_wait → running`；接受取消后待领取与在途项收敛为 `cancelled`。终态不可逆 |
| Attempt | 领取产生 `running`；落盘 `succeeded / failed / retryable / expired / cancelled` 之一；全链路可查询 |
| Cancel | `cancel_requested` 返回 202，已 `cancelled` 返回 200，其他终态返回 `409 RUN_TERMINAL`。取消先写入时，晚到 Worker 不得提交新结果；既有工件与终态保留 |

P3 报告持久化队列复用同一 Dispatcher 和 Celery。Dispatcher 短事务选取到期报告并写下一次派发时间，消息丢失时可重发；Worker 通过报告行锁、租约和有界尝试处理，旧写回无效。报告计算在 API 事务外，发布 ready 时一次性提交摘要与配对索引。

## 性能路径与 SSE

- **P2-04/05 先轮询。** 进入详情立即读取 `GET /api/v1/runs/{run_id}`，非终态默认每 5 秒回查，避免并发重叠；仅接收当前空间与运行的最新 `progress_seq`。终态刷新明细；若统计仍为 `provisional`，有限回查后保留更新时间和手动刷新。离开页面、切换空间或失权时停止，网络异常退避并允许重试。SSE 延迟预算不用于轮询。
- 列表使用有索引的游标查询，仅含显示列，默认 50、最大 200。Vue 虚拟滚动按可见行渲染；ECharts、详情、对比列、Trace 为空时不加载。筛选切换取消旧请求。
- `run_summaries` 对 Item 状态增量计数，`runs.progress_seq` 在同一事务递增。异步投影聚合目标分数、P95 与用量至 Run Summary。异步指标带 `as_of` 与 `provisional`，终态统计经校验对账；P2-08 再以最多 60 秒刷新 `overview_daily`，仪表盘不扫描原始载荷。
- **P2-08 增加 SSE 与概览缓存。** 浏览器用同源 `fetch` 读 `text/event-stream`，支持 `X-Workspace-ID` 和 `Last-Event-ID`。SSE 读当前 PostgreSQL 计数与序号，Redis Pub/Sub 仅用于唤醒；掉线重连发最新完整快照，跳过中间进度是有效行为。异步定时回查目标 1 秒，每 15 秒心跳，不持有长数据库连接。
- SSE 合并频繁事件，认证撤销检测周期上限 15 秒。Caddy 禁用该路由缓冲、禁止中间缓存。网络失败用退避重连并临时每 5 秒轮询，界面明确“刷新中”和最新确认时间。更新延迟以 DB 事务提交到浏览器收到覆盖该序号的事件为准，预算见 [测试计划](06-test-plan.md#性能预算与测量)。
- Redis 缓存仅用于工作区级 Overview 投影，TTL ≤ 30 秒，键包含工作空间、允许的时间窗口和投影版本，终态更新后失效。Redis 故障读 SQL 投影，限速或预算无法确认时暂停真实调用。仪表盘查询超时时只返回授权范围内最近一次成功投影并标陈旧；无成功投影返回 503。权限检查、凭据、样本详情、门禁结论以 DB 核验。

## 安全和数据边界

P1 本地账号由受控管理入口建立，密码采用 Argon2id，会话为可撤销随机令牌的服务端摘要。登录尝试在 PostgreSQL 内短事务计数，按来源和归一后的登录名限流，存带服务端密钥的摘要并清理过期桶。业务请求显式进入一个工作空间，服务端检查成员与角色；跨空间 ID 统一 404。会话 Cookie 为 HttpOnly、SameSite=Lax，HTTPS 下 Secure，非安全方法检查 Origin 和会话 CSRF 令牌。开发 Bearer 仅 local/test。

P2 OpenAI 兼容端点从服务端注册配置解析，固定 HTTPS 主机、端口和路径。拒绝客户端 URL、自动重定向、环境代理和未经批准的 IP。通过出站策略与实际连接目标绑定校验，避免 DNS 解析后地址变化；私网模型需单独批准的出口及目标规则，始终禁止 loopback、link-local 和 metadata。起始连接、读取、总时限拟定 3/30/45 秒，按供应商压测调优；无 SDK 隐式重试。JWT/OIDC、开放注册和任意用户代码均不进入首版交付范围。

日志关联 Request ID、workspace_id、run_id、item_id、attempt_no，禁止记原始输入、输出与秘密。指标标签使用有界集合。浏览器以纯文本展示模型和工具载荷，敏感详情需 operator，所有降级仍执行权限检查。
