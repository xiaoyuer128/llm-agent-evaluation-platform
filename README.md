# LLM Agent Evaluation Platform

**AI Evaluation & Release Assurance Platform**。面向 LLM 和 Agent 应用研发团队的自托管评测、质量分析与发布决策平台。

团队更新模型或 Prompt 后，哪些原来正确的案例退化了？即使平均分上涨，关键业务是否仍满足发布条件？项目围绕这两个问题组织评测、回归和审批。

## 当前状态

**v1.1 路线已合入，本次细化方案待审查。** 截至 2026-12-28，核对基线为 `main@ba36e8a`。

- **主线可用**　数据集版本、Fake 模型配置、确定性评分、工作空间隔离，以及 [P1-02 本地账号与成员授权](https://github.com/xiaoyuer128/llm-agent-evaluation-platform/pull/4)。
- **分支待验收**　[P1-03 工作台](https://github.com/xiaoyuer128/llm-agent-evaluation-platform/commit/03d824d72db5d11f2071208da1508368e4d8e80e) 已有登录、导入和发布页面，尚未合入上述主线。
- **后续计划**　经授权后，验收 P1-03，合入后接 P1-04 同源部署。P2-01 可并行准备受控模型配置和规则模板。两条路径在 P2-02b 汇合。真实模型、Run、调度、回归报告和生产部署均待交付。见 [进度与证据](docs/09-development-progress.md)。

## 核心流程

| 交付顺序 | 用户能够验证什么 | 结束标志 |
| --- | --- | --- |
| 1 · 首次真实评测 | 在已配置空间发布 10 条合成售后工单，Quick 选一个真实模型和规则模板，确认预算后启动 | P2-06 用浏览器核对逐条评分、用量、延迟与 Manifest |
| 2 · 找到退化 | 只改 Prompt 或模型，重跑同一版本，逐条比较得分、硬规则与缺失证据 | P2-07 定位两次 Run 的差异和证据 |
| 3 · 决定是否发布 | 对冻结基线执行规则门禁，复核后由 CI 读取决定，将失败案例脱敏加入回归集 | P3-03a、P3-03b、P3-04 演练阻断、修复、双侧重跑与放行 |
| 4 · 扩展和上线 | 补全管理页、Advanced、Overview、SSE、可信 Judge、Agent 终态与轨迹校验 | 按各自用例验收，P5 单独验证 HTTPS、恢复与性能 |

先审 [实施顺序与任务](docs/10-implementation-tasks.md)，再按 [单任务 Prompt](docs/11-vibe-coding-prompts.md) 授权。编号保留来源，优先级按用户验收顺序排列。

## 目标架构与技术栈

Vue 3、TypeScript、Vite、Element Plus、Pinia、ECharts。后端采用 Python 3.12、uv、FastAPI、Pydantic 2、SQLAlchemy 2、PostgreSQL 17、Alembic、Celery、Redis。模型使用 OpenAI 兼容适配器，Judge 和 LangGraph 按阶段启用。部署使用 Docker Compose、Caddy 和 GitHub Actions。详见 [架构图](docs/03-architecture.md#目标架构) 与 [数据库 ER 图](docs/04-database-design.md#数据库-er-图)。

## 文档导航

| 文档 | 主题 |
| --- | --- |
| [01 项目需求](docs/01-requirements.md) | 定位、目标用户、六项产品设计和验收 |
| [02 技术选型](docs/02-tech-stack.md) | 栈、组件边界与 ADR |
| [03 系统架构](docs/03-architecture.md) | 目标拓扑、Run、SSE、安全 |
| [04 数据库设计](docs/04-database-design.md) | ER、迁移、约束、索引和用量 |
| [05 API 设计](docs/05-api-design.md) | 请求、响应、权限、状态和错码 |
| [06 测试计划](docs/06-test-plan.md) | 功能与性能验收 |
| [07 AI 评测方案](docs/07-evaluation-design.md) | 证据、规则、Judge、Agent、门禁 |
| [08 部署与运维](docs/08-deployment.md) | Compose、凭据、监控、恢复和上线 |
| [09 开发进度](docs/09-development-progress.md) | 基线事实、历史和审查决定 |
| [10 实施任务](docs/10-implementation-tasks.md) | P1–P5 工程交付、验收与并行依赖 |
| [11 Vibe Coding Prompts](docs/11-vibe-coding-prompts.md) | 按任务执行的复制模板 |
| [12 产品体验](docs/12-product-experience.md) | 导航、11 页交互和页面失败状态 |
| [13 竞品研究](docs/13-competitive-analysis.md) | 官方证据、版本边界、许可证与借鉴 |
| [AGENTS.md](AGENTS.md) | 仓库级 AI Coding 规范 |

## 当前本地验收

准备 Git、Python 3.12 和 uv。执行 `uv sync --locked`、`uv run --locked ruff check .` 和 `uv run --locked pytest tests/unit`。仓库的 Compose 目前只提供 PostgreSQL 17，数据库迁移和隔离测试的入口见 [部署文档](docs/08-deployment.md#当前可运行范围)。
