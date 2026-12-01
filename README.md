# LLM Agent Evaluation Platform

**AI Evaluation & Release Assurance Platform**。面向 LLM 和 Agent 应用研发团队的自托管评测、质量分析与发布决策平台。

用固定版本的数据集和评分模板运行实验，在同一页面定位失败样本、查看证据、比较候选与基线，并按可审查的政策决定是否发布。产品遵循 **Simple by Default. Powerful When Needed.**

## 当前状态

v1.0 是产品设计基线。已有 Python 工程、FastAPI、PostgreSQL 首次迁移、数据集管理和版本发布、模型配置、Fake Provider、确定性评分器。这些是截至 M1-07 的可复用成果。工作空间账号、Vue 管理台、真实模型、运行 API、Celery、Judge、Agent 和正式部署按 P1–P5 交付。当前没有线上演示地址，所有性能指标待实测。参见 [开发进度](docs/09-development-progress.md)。

## 核心流程

选择数据集版本 → 选择模型与评分模板 → 确认并启动 → 自动进入运行结果 → 行内查看失败样本或打开详情 → 比较基线、复核门禁。Agent 团队还可以用行为契约验收工具调用和任务结果。

| 阶段 | 面向用户的交付 |
| --- | --- |
| P0 | v1.0 设计、竞品研究、实施规范与验收契约，等待人工审查 |
| P1 | 登录、工作空间、数据集页面和可启动的 Docker Compose 环境 |
| P2 | Quick/Advanced LLM 评测、真实模型、异步进度、结果及样本对比 |
| P3 | Judge Trust Center、失败转回归、发布门禁与人工复核 |
| P4 | Agent Behavior Contract 与执行轨迹 |
| P5 | 受保护的线上访问、监控、备份恢复和性能验收 |

## 架构与技术栈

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
