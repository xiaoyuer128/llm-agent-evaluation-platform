# AGENTS.md

## 产品与开工门槛

本项目是自托管 AI Evaluation & Release Assurance Platform。v1.1 路线已进入主线，本次细化方案待人工审查。采用模块化单体，API 与 Worker 分进程。优先打通一次真实 Quick 评测，再比较两次运行、核对关键退化、生成规则门禁报告、复核和回归重跑。任务编号用于追溯，执行顺序以 [任务依赖](docs/10-implementation-tasks.md) 为准。

每次先检查 Git、现有实现、[产品需求](docs/01-requirements.md)、[任务清单](docs/10-implementation-tasks.md)和所改范围的 [数据库](docs/04-database-design.md)、[API](docs/05-api-design.md)、[产品体验](docs/12-product-experience.md)与[测试计划](docs/06-test-plan.md)。保留用户已有修改，复用 M1-07 前的成果。按指定任务边界实施，禁止提前生成其他阶段的空模块。

## 栈与职责

| 位置 | 职责 |
| --- | --- |
| `backend/app/api/`、`schemas/` | FastAPI 路由、授权、协议与 Pydantic 2 输入输出 |
| `backend/app/domain/`、`db/`、`alembic/` | 业务、状态、事务、同步 SQLAlchemy 2、PostgreSQL 17 与迁移 |
| `backend/app/evaluation/`、`adapters/` | 纯评分与外部执行协议，分开校验候选、Judge 和 Agent |
| `backend/app/worker/`（P2） | Celery 单执行项任务、Redis、重试与租约；复用领域服务 |
| `frontend/`（P1） | Vue 3、TypeScript、Vite、Element Plus、Pinia、ECharts；同源 API |
| `tests/`、`scripts/` | pytest、浏览器与部署验证，不使用 SQLite 替代 PostgreSQL |

Python 3.12 使用 uv 锁定依赖，Ruff 校验。公开函数完整注解，Python 用 snake_case、类用 PascalCase。Pydantic 外部对象拒绝额外字段。Router 委托领域服务，API 进程禁止长时间模型调用和用 BackgroundTasks 处理评测。使用 Request/工作单元级 Session，禁止全局 Session 和隐式提交，模型 I/O 在事务外。Alembic 管理结构，禁止启动时 create_all 和自动迁移。

## 权限、安全与体验

- 认证、工作空间和角色都在服务端检查。资源、游标、缓存、SSE 订阅绑定工作空间，测试跨空间 ID 与撤权。写操作要满足 CSRF 约束。
- 只接收已批准的端点引用，禁止前端传凭据。凭据通过主机受控入口写入、加密保存；禁止日志输出 Auth、密钥、连接串和完整模型载荷。错误保留 Request ID，返回安全码与受控位置。
- Quick 默认只选择数据集、模型和模板，Advanced 展开高级项。新增视图先设计 loading/empty/error/权限，默认分页，内容按需加载。失败诊断用行内摘要及侧栏详情，支持导回原列表位置。
- 保留状态机、工作空间隔离、评分技术失败与零分、用量未知、幂等、租约、预算和证据语义。改变已定契约、锁顺序、数据边界、存储和调度须先确认。

## 测试、Git 和 AI 流程

1. 选一个 [Prompt](docs/11-vibe-coding-prompts.md)，确认依赖、允许文件、契约和验收。前后端同意 OpenAPI 后再并行，禁止把前端 Mock 当成联通证明。
2. 每项功能附关键测试。跑 Ruff、pytest 与本任务适用的迁移、契约、UI 或部署命令，记录通过、失败和未运行原因。无实测数据时标记待验收。
3. 检查完整 diff、范围和密钥，单任务一个提交，使用 `feat:`、`fix:`、`docs:` 等前缀。按授权推送，禁止 force push。需要人工审查时停在审查分支。
4. 路线审查、各分支合并、开发任务授权、外发与费用批准各自独立。核实上游已合并和验收证据后再开工。无明确供应商、端点、模型、地区、数据范围和预算（Token、币种与金额、调用次数）授权时仅用 Fake/stub，真实调用标为待验收。默认 CI 不调用付费模型。
5. 比较前固定两个 Run/Target、数据 checksum 与评分版本。关键案例单列，缺证据不得放行。先由受保护的发布流程绑定变更、两侧版本与报告，CI 只读预期报告，必须同时满足 ready、passed、allowed。保留旧报告，新增回归样本须脱敏并发布新版本，双方在新版本上重跑。
