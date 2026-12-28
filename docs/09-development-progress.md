# 09 开发进度

**2026-12-28 · v1.1 路线已合入，细化方案待审查。** 本页区分主线成果、分支实现、历史测试证据与待开发能力。

## 仓库事实

本轮从 GitHub 核对的 [main 基线](https://github.com/xiaoyuer128/llm-agent-evaluation-platform/commit/ba36e8a6a71a487553c7d7ff54999d47e111e593) 为 `ba36e8a6a71a487553c7d7ff54999d47e111e593`，已包含 [PR #4](https://github.com/xiaoyuer128/llm-agent-evaluation-platform/pull/4) 的合并提交 `49e09b7` 和 v1.1 路线初稿 `37d62c6`。初稿以 P1-02 的 `98d839c` 为检查点。本轮仅更新文档，未验收新功能。

**P1-03 已有独立实现。** [`codex/p1-03-dataset-workbench` 的 03d824d](https://github.com/xiaoyuer128/llm-agent-evaluation-platform/commit/03d824d72db5d11f2071208da1508368e4d8e80e) 含 Vue 登录、选空间、JSONL 导入发布、十条样例及 Playwright 用例，尚未进入上述主线。已核对代码和用例清单，执行结果须随分支验收另行核实。复用已有工作台，不重复初始化。

历史上，P0 启动核对本地与 GitHub main 均为 `f94c3df0e631ab31a7ee559e88e79bd8b888a5f1`，工作区在开始时干净。已有 README 中“M1 尚未开始”属于旧状态，以下以实际提交与代码为准。

| 已完成 | 提交 | 可复用能力 |
| --- | --- | --- |
| M1-01 | `79a15b0` | Python 3.12、uv、Ruff、pytest、基础包 |
| M1-02 | `1fab703` | Settings、凭据脱敏、JSON 日志和 Request ID 上下文 |
| M1-03 | `a719590` | FastAPI 应用工厂、探针、Swagger、统一错误与本地身份角色 |
| M1-04 | `16d69c4` | 同步 Session、五张表和 `0001_m1_core`、版本 readiness、PostgreSQL Compose 声明 |
| M1-05 | `cbb2bc8` | 数据集、签名游标、JSONL 预览和导入、发布校验和、归档、主体 UUID |
| M1-06 | `06b690c` | 模型配置版本和审计、Fake Provider、适配器统一响应/错误 |
| M1-07 | `f94c3df` | Exact/Decimal/JSON、权重、硬门禁、0/null 语义和证据 |
| P1-01 | `5406379` | 现有五表 Workspace 回填、组合外键、隔离 Cursor、受控开发身份 |
| P1-02 | `98d839c` → `49e09b7` | 本地账号、Session、成员授权、登录审计和 `0003_p1_authentication` |

P1-02 加入按空间 bootstrap 的本地账号、Argon2id、固定 12 小时的 PostgreSQL Session、Exact Origin/CSRF、原子限流、成员管理和跨空间账号管理。新迁移保留历史审计 UUID、时间和触发器，以独立映射记录来源。已实现的认证契约见 [API](05-api-design.md) 和 [数据库](04-database-design.md)。

2026-12-04 本地 P1-02 验收记录（Windows、Python 3.12.13、PostgreSQL 17.12）显示 Ruff 通过、pytest 全量 370 通过，失败和跳过均为 0。专项 59 项包含在全量内。该记录不代表本轮重测、CI 或 Docker 验收。

此前已留存验收记录为 M1-06 真实 PostgreSQL 17.12 的 30 项集成测试，M1-07 的 98 项评分专项和 168 项完整单元测试。P0 复跑锁定同步、Ruff 和 168 项单元测试通过。Docker Compose 命名卷仍待 P1 验收。Vue 主线联调、队列运行、真实模型、Judge、Agent、线上环境和性能基准仍待对应任务验收。历史 M1-08/09 尚未完成，其联调与 CI 目标并入 P1–P2。

## 路线调整记录

v1.1 沿用 v1.0 栈、已发布版本、Workspace 和评分契约。代码核对发现 `api/datasets.py` 已有导入与发布，尚无样本分页 GET。`schemas/model_configs.py` 只接受 Fake。`pyproject.toml` 的 HTTPX 仍是开发依赖。主线没有 Run 路由、真实适配器、Worker 或 Vue 工程。P1-03 仅使用已存在的导入和版本接口，样本分页延至 P1-05。

本次细化把 P1-03 复验与 P2-01 配置准备分开。先以 Fake 与 stub 验证同源交互、调度、用量和错误，再单独批准真实调用。P2-07 从两次运行定位分差，P3-03a 才按政策判定关键退化。V1-34 以 40 条夹具演练阻断和修复，再加入一条边界变体，在 41 条新版本上重新取证。旧审批不得继承。

| 里程碑 | 需要留存的证据 | 状态 |
| --- | --- | --- |
| P2-06 首次真实评测 | 获批范围、数据摘要、Run/Target、十条结果、Manifest、费用和浏览器记录 | 待开发，未调用 |
| P2-07 版本回归 | 基线与候选、唯一变更项、逐样本差异和缺失原因 | 待开发 |
| P3-03a / P3-03b / P3-04 发布保障 | 规则报告、独立审批、CI 阻断与放行、失败入库后双侧重跑 | 待开发 |

## 新里程碑

| 阶段 | 当前状态 | 产品退出 |
| --- | --- | --- |
| P0 | v1.0 已进入 P1 | v1.0 产品、API、数据、UX、竞品、执行 Prompt 和验收一致 |
| P1 | P1-01、P1-02 已合并，P1-03 分支待验收 | P1-04 验收同源登录、数据集发布与 Compose，P1-05 补齐管理页 |
| P2 | 待开发 | 先验真实 Quick 与逐例对比，Advanced、SSE 和 Overview 后补 |
| P3 | 待开发 | 先验规则门禁、复核和失败转回归，再验 Judge 与校准 |
| P4 | 待开发 | Agent 行为契约、工具轨迹和可重算指标 |
| P5 | 待开发 | 正式 HTTPS、监控、安全及恢复、性能验收 |

## 设计历史

v0.1 建立目标架构。v0.2 细化事务发件箱、租约、评分、预算和文档开发规范；原文及旧图可在 [历史基线](https://github.com/xiaoyuer128/llm-agent-evaluation-platform/tree/f94c3df0e631ab31a7ee559e88e79bd8b888a5f1/docs) 查阅，目录中的旧 PNG 仍是历史资产。v1.0 调整为 P0–P5，复用可验证代码并引入全栈首次评测、证据、可用性和上线验收。新任务见 [实施清单](10-implementation-tasks.md)。

## 待审查决策

| 决策 | 初始方案 | 确认时间 |
| --- | --- | --- |
| 身份与隔离 | 自托管本地账号、受控 CLI 与 Web 会话。历史记录和 Actor 均可追溯至导入空间 | P1-02 已确认，P1-04 验证反向代理配置 |
| 模型、费用、数据外发 | 受控 OpenAI 兼容端点、版本密文凭据、硬预算；先用合成数据 | P2-01 起准备清单，P2-06 前确认供应商、端点、模型、地区、数据范围、Token、币种与金额、调用次数 |
| 门禁与 Judge | 规则门禁先行，证据不足阻断，复核单独保存 | P3-03a 前确认基线、阈值、关键标签与留存，P3-02 前确定专家和金标规模 |
| Agent 契约 | 代码注册、只读夹具 | P4 前确认业务任务、工具清单与验收边界 |
| 正式自托管 | 单节点、经批准域名、TLS、留存与恢复；先按 4 vCPU / 8 GB 基准 | P5 前确认部署商、域名、留存期、RPO/RTO、服务级目标和值班人 |

## P1-02 本地运行

1. 在进程环境设置 APP_ENV、DATABASE_URL、CURSOR_SIGNING_KEY 和已批准的 AUTH_ALLOWED_ORIGINS、AUTH_RATE_LIMIT_KEY，再执行 `uv run --locked alembic upgrade head`。Origin 配置为 JSON 数组，例如 `["http://127.0.0.1:8000"]`，限流密钥至少 32 字符、单独生成。
2. 对现存 Workspace 执行 `uv run --locked python -m scripts.accounts bootstrap-admin --workspace-id <UUID> --login-name <NAME>`。每个空 Workspace 可初始化一次。终端隐藏输入并要求确认，新密码长度 15–1024 字符。
3. 使用 `create-user --workspace-id <UUID> --admin-login <ADMIN> --login-name <NAME>` 从主机创建后续账号。管理员需验证自身密码并在操作空间有有效 Admin 角色，再通过成员接口分配 Workspace 角色。
4. 使用 `disable-user`、`enable-user`、`revoke-sessions` 处理账号级操作，参数为 `--workspace-id <UUID> --admin-login <ADMIN> --user-id <UUID>`。多空间目标仍需全部空间的 Admin 权限。无成员的账号仅由受控 CLI 管理。
5. 直接启动 API 使用 `uv run --locked uvicorn backend.app.main:app --no-proxy-headers`。生产的同源 HTTPS 终止及可信代理设置待 P1-04；Session Auth 需要预先配置 HTTPS Origin 和专用限流密钥。

本轮停在文档 Draft PR 审查。路线批准、任务授权、分支合并与真实外发分别确认。后续可分别授权 P1-03 复验和 P2-01 离线配置。P1-04 需先核实 P1-03 已验收并合入。
