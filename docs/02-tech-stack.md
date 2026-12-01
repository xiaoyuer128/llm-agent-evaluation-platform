# 02 技术选型

**v1.0 目标栈 · 按阶段交付。** 现有仓库的安装版本以 `uv.lock` 为准，新增依赖随实施提交锁定文件和兼容验证。

| 边界 | 技术 | 首次交付 | 理由 |
| --- | --- | --- | --- |
| 浏览器 | Vue 3、TypeScript、Vite、Element Plus、Pinia | P1 | 组件复用、表单与虚拟表格；Pinia 存轻量客户端状态 |
| 图表 | ECharts | P2 | 概览、对比和用量；图表模块按需加载 |
| API | Python 3.12、uv、FastAPI、Pydantic 2、HTTPX | 已有基础，P1–P2 扩展 | OpenAPI、严格边界及可测试的同步适配器 |
| 存储 | PostgreSQL 17、SQLAlchemy 2 同步 Session、psycopg 3、Alembic | 已有基础，P1 隔离迁移 | 单一业务事实源，支持组合外键、JSONB、事务及预聚合 |
| 账号与凭据 | Argon2id 密码哈希、服务端不透明会话、AES-256-GCM 模型凭据加密 | P1、P2 | 复用 PostgreSQL，主密钥单独挂载，算法依赖在实施时锁定 |
| 异步 | Celery Linux prefork、Redis broker 与可丢失缓存 | P2 | 进程级样本并行、多进程 Worker 与有界重试 |
| AI | Fake（已有）、OpenAI 兼容 HTTPX（P2）、结构化 Judge（P3）、LangGraph+Tool Registry（P4） | 分阶段 | 同步协议统一结果、阶段用量、超时和错误 |
| 自托管 | Docker、Compose、Caddy、GitHub Actions、pytest、Ruff；浏览器端采用 Playwright | 已有测试基础，P1–P5 扩展 | 同源代理、可重现镜像、本地与 CI 同一验证口径 |

## 技术决定

- **ADR-01 同步 SQLAlchemy 与同步模型适配器。** 每请求或工作单元独立 Session，外部 I/O 在事务外。SSE 是异步 HTTP 流，使用异步等待和短时线程池读取，不持有长事务。
- **ADR-02 PostgreSQL 为业务事实。** Redis 丢失可恢复，Celery 结果后端禁用。事务发件箱、执行租约、领取序号与唯一终态记录共同校验。
- **ADR-03 按样本并行。** 一个 Celery 任务处理一个 RunItem，按候选→Judge 执行，分别限流、计量和归类错误。先以 2 个 Worker 子进程启动基准，是否增加到 4 个由实测决定。压测证明主要等待模型 I/O 且供应商有余量后才试验 `asyncio`。
- **ADR-04 同源模块化单体。** Caddy 服务静态包并转发 API，API、迁移、Dispatcher 和 Worker 使用同一后端镜像。此版本选用单节点部署，不引入 Kubernetes、Kafka、微服务、独立 OLAP 或对象存储。
- **ADR-05 渐进 UX 与延迟预算。** 列表采用游标分页、Element Plus 虚拟滚动、按需数据和可复用状态组件。SSE 推送进度，详情、证据和 Trace 单独加载。
- **ADR-06 受控 Agent。** LangGraph 只编排注册图与工具，评分器独立运行。P4 使用确定性只读夹具，图及工具版本写入 Manifest。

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
