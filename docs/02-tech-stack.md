# 02 技术选型

**v1.1 路线细化 · 待人工审查。** 沿用 v1.0 技术栈，调整引入顺序。已锁依赖以 `uv.lock` 为准，新增依赖在对应任务中锁定并验证兼容性。以下时间点按[实施任务](10-implementation-tasks.md)解释，任务编号保留原阶段归属。

| 边界 | 技术 | 首次交付 | 理由 |
| --- | --- | --- | --- |
| 浏览器 | Vue 3、TypeScript、Vite、Element Plus、Pinia | P1-03 分支待验收 | 登录、空间切换、导入与发布先行，轻量状态按空间隔离 |
| 图表 | ECharts | P2-08 | 首次结果和回归差异用表格与证据，后续概览图表按需加载 |
| API | Python 3.12、uv、FastAPI、Pydantic 2 | 已有 | 复用 OpenAPI、输入校验、权限与错误结构 |
| 存储 | PostgreSQL 17、SQLAlchemy 2 同步 Session、psycopg 3、Alembic | 已有，P1-01 已合并 | 单一业务事实源，组合外键、JSONB、事务及预聚合 |
| 账号与凭据 | Argon2id、服务端会话、AES-256-GCM 模型凭据加密 | P1-02 账号已合并，P2-01 计划加密 | 账号复用 PostgreSQL，凭据主密钥独立挂载 |
| 异步 | Celery Linux prefork、Redis broker | P2-02b | 按样本并行、有界重试，P2-08 再用 Redis 辅助缓存和进度提示 |
| 模型执行 | Fake（已有）、OpenAI 兼容 HTTPX | P2-03 用 stub 验证，P2-06 验收真实模型 | HTTPX 目前仅在开发依赖组，适配器交付时纳入运行依赖并验证无开发依赖的 Worker 镜像 |
| 评测与发布 | 已有纯 Python 规则、版本化门禁、结构化 Judge、LangGraph 与 Tool Registry | P3-03a/b 先交付规则门禁，P3-01/02 再接 Judge，P4 扩展 Agent | 可核验的业务条件优先由确定性规则判定，校准后再让 Judge 参与发布 |
| 自托管 | Docker Compose、Caddy、GitHub Actions、pytest、Ruff、Playwright | 已有 PostgreSQL Compose 与后端测试，P1-04 交付应用栈 | 同源代理、可重现镜像、本地与 CI 同一验证口径 |

P1-03 分支的前端工具链为 Node.js 22.22.0、npm 10.2.3 及 `package-lock.json`。P1-04 以实际合入的版本构建并对照 [部署验收](08-deployment.md)，另验 Caddy 同源访问。

## 技术决定

- **ADR-01 同步 SQLAlchemy 与同步模型适配器。** 每请求或工作单元独立 Session，外部 I/O 在事务外。SSE 是异步 HTTP 流，使用异步等待和短时线程池读取，不持有长事务。
- **ADR-02 PostgreSQL 为业务事实。** Redis 丢失可恢复，Celery 结果后端禁用。事务发件箱、执行租约、领取序号与唯一终态记录共同校验。
- **ADR-03 按样本并行。** 一个 Celery 任务处理一个 RunItem，按候选→Judge 执行，分别限流、计量和归类错误。先以 2 个 Worker 子进程启动基准，是否增加到 4 个由实测决定。压测证明主要等待模型 I/O 且供应商有余量后才试验 `asyncio`。
- **ADR-04 同源模块化单体。** Caddy 服务静态包并转发 API，API、迁移、Dispatcher 和 Worker 使用同一后端镜像。此版本选用单节点部署，不引入 Kubernetes、Kafka、微服务、独立 OLAP 或对象存储。
- **ADR-05 渐进 UX 与延迟预算。** P2-04 提供 Run 快照，Quick 客户端先轮询。P2-08 复用同一快照与进度序号接 SSE，保留轮询降级。列表采用游标分页、虚拟滚动和按需加载，详情、证据和 Trace 单独读取。
- **ADR-06 受控 Agent。** LangGraph 只编排注册图与工具，评分器独立运行。P4 以只读夹具提供的可核验业务终态判定任务完成，另查必需或禁止的操作与参数；图及工具版本写入 Manifest。无生产写操作。
- **ADR-07 先比较，再授权发布。** P2-07 复用同一评分器和快照按样本比较两次 Run。P3-03a 使用版本化政策计算报告，P3-03b 提供复核与只读 CI 判定。重用 PostgreSQL 和现有任务调度设计，不为报告另建队列系统。要求可信 Judge 的政策在校准能力可用前不得放行。

## P2 Celery 参数起点

| 选项 | 拟定值 | 关系与验收 |
| --- | --- | --- |
| `task_acks_late` | `True` | 事务写回、记录重试或确认重复后 ACK |
| `task_reject_on_worker_lost` | `False` | 子进程退出优先由数据库按租约恢复，避免持续崩溃的消息立即重投 |
| `worker_prefetch_multiplier` | `1` | 限制长任务预取，减少队列饥饿 |
| `task_soft_time_limit`、`task_time_limit` | 100 秒、120 秒 | 外部调用限时更短，软超时记账，硬超时由恢复扫描兜底 |
| Redis `visibility_timeout` | 600 秒 | broker、Worker 配置统一，超过硬超时与正常 ACK 窗口。若仍重复，校验状态及派发序号 |
| 业务重试 | 单项最多 3 次尝试；单事件最多 5 次发布 | 对暂态失败退避，认证和契约错误直接终止，数据库上限只能由受控配置调整 |

参数全部待 P2 验收。Celery 配置语义见 [官方配置](https://docs.celeryq.dev/en/stable/userguide/configuration.html) 与 [Redis Transport](https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/redis.html)。竞品的机制、许可证与已核验边界见 [竞品研究](13-competitive-analysis.md)。
