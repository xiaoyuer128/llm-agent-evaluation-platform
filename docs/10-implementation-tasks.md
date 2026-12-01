# 10 P1–P5 实施任务

**v1.0 计划 · 全部待实施。** P0 人工批准前仅可审阅文件。每个任务形成一个可审核提交，前置验收后才接入下游。实际范围以项目负责人当次授权为准，表中目录是后续建议边界。历史 M1-01 至 M1-07 已完成内容继续复用，见 [开发进度](09-development-progress.md)。

## 执行顺序

- P1 先冻结身份、工作空间 Header、现有兼容路径和错误模型。认证 API 与 Vue 壳可在示例通过契约检查后并行，真实联调先过授权和隔离测试，再验证部署。
- P2 可并行开发配置、运行领域、读取契约和 UI。迁移串行合入，真实适配器与计费在运行骨架上接入，UI 用固定 OpenAPI 示例开发，最后由实端闭环阻断验收。
- P3 先有 Judge 与评分证据，再做校准和门禁。Failure-to-Regression 独立实现。前后端复用冻结的状态、字段和样例。
- P4 先通过契约与工具注册，再通过 Trace UI 和指标回归。P5 可并行筹备恢复和性能，正式上线依赖安全、恢复、容量和实际性能审查。

## 任务和完成条件

| 编号 | 交付 | 依赖与并行 | 实现内容 | 建议文件范围 | 验收和用例 |
| --- | --- | --- | --- | --- | --- |
| P1-01 | 工作空间迁移和资源隔离 | P0 人工批准 | 为既有五表迁移工作空间并新增身份表；对齐已有数据集和模型路由、事务及 cursor | alembic/versions/、backend/app/db/、backend/app/domain/、backend/app/api/、backend/app/schemas/、tests/integration/、tests/api/ | 从空库及 M1-07 快照升级，checksum、审计、引用一致；组合 FK 与跨空间路径测试通过（V1-12） |
| P1-02 | 本地账号、会话和成员授权 | P1-01 | 实现 CLI 账号初始化、Argon2id、会话、Origin/CSRF、工作空间成员、限流及撤销；生产 fail closed | backend/app/core/、backend/app/api/、backend/app/domain/、backend/app/db/、backend/app/schemas/、scripts/、tests/、pyproject.toml、uv.lock | 两个账号分别验证登录、角色、会话撤销、跨空间、最后管理员与审计（V1-11） |
| P1-03 | Vue 壳和数据集工作台 | P1-01、P1-02 的 OpenAPI 和样例先冻结；最终联调依赖 P1-02 | 创建 Vue 工作区、登录和导航；数据集列表／版本、dry run、导入、发布、归档，Settings 提供 Fake 配置及成员入口 | frontend/、tests/e2e/ | 浏览器完成登录、角色切换、导入发布与错误恢复；键盘和空态可继续（V1-13） |
| P1-04 | Compose 交付和 CI | P1-02、P1-03；构建可与 UI 联调并行 | 构建前后端镜像，Caddy 同源，迁移 one-shot，增加真实 PostgreSQL 契约及浏览器流水线 | Dockerfile、docker-compose.yml、.env.example、Caddyfile、frontend/ 构建入口、.github/workflows/、scripts/、tests/ | 空环境一键启动，数据库重启确认命名卷、快照升级，CI 给出真实记录（V1-12、V1-14） |
| P2-01 | 模型、凭据、Prompt 与评分 Profile | P1-04 | 实现受控 Endpoint、离线加密管理、价格版本、Prompt/规则 Profile、内置 Quick 模板，服务端校验和审计 | backend/app/core/、backend/app/api/、backend/app/schemas/、backend/app/domain/、backend/app/db/、alembic/versions/、scripts/、tests/、锁文件及部署密钥声明 | 管理员能创建真实模型配置引用，凭据无明文泄露；模板不可变，跨空间引用被拒（V1-22） |
| P2-02 | 运行 API、Manifest 与可靠调度 | P2-01 的模型和 Profile 契约；集成依赖 P2-01 | 提交/列表/取消、Manifest 和批量持久化；用 Fake 验证 Outbox、lease、限次派发、Attempt、恢复与最终计数 | backend/app/api/、backend/app/schemas/、backend/app/domain/、backend/app/db/、backend/app/worker/、alembic/versions/、docker-compose.yml、tests/ | 同键并发仅一 Run，Manifest 可重算，断连、重投、SIGKILL、过期及取消保持结果唯一（V1-21、V1-24） |
| P2-03 | 真实模型执行和成本台账 | P2-01、P2-02 | 实现 OpenAI 兼容 HTTPX 适配器、严格出站许可、Provider 按 endpoint 限制、持久化预留与结算；Fake 保持可重复 | backend/app/adapters/、backend/app/core/、backend/app/domain/、backend/app/db/、backend/app/worker/、alembic/versions/、tests/ | 用 stub 演练可重试和不可重试错误、费用竞态、超时未知；获批小样本完成真实调用（V1-22） |
| P2-04 | 进度、投影和读取 API | P2-02；用量相关集成依赖 P2-03 | 从状态和用量生成 Summary/Overview、对比页、Item/Manifest 并实现 SSE 回查、授权和缓存降级 | backend/app/api/、backend/app/schemas/、backend/app/domain/、backend/app/db/、backend/app/worker/、alembic/versions/、Caddyfile、tests/ | 契约、零值/未知、断线重连、撤权、游标及 1000 项读取可对账（V1-23、V1-24） |
| P2-05 | Quick/Advanced 和结果诊断 UI | P2 API 契约及 fixture 冻结后可并行；集成依赖 P2-03、P2-04 | 完成 Wizard、Overview、Run Detail、并排对比及 Failure Inspector，处理幂等、SSE、遮罩和锚点恢复 | frontend/、tests/e2e/ | 浏览器启动评测自动进运行页，可用键盘完成行内→侧栏→原位置，区分低分、失败和不可用（V1-23、V1-24） |
| P2-06 | 首轮正式 LLM 评测验收 | P2-01 至 P2-05 | 用已批准的真实模型和小样本走端到端；保存 Manifest、运行与成本复算证据，记录性能基础盘 | tests/e2e/、tests/integration/、scripts/、docs/09-development-progress.md | 真实调用与 Fake 分开记录；首次用户试验结果、浏览器、对比和成本可复核；失败如实标注（V1-22、V1-23、V1-24） |
| P3-01 | 版本化 Rubric 与 Judge 执行 | P2-06 | 扩充 Profile、结构化 Judge 输出，阶段隔离、候选工件复用、用量、评分证据与候选注入防护 | backend/app/evaluation/、backend/app/adapters/、backend/app/domain/、backend/app/db/、backend/app/worker/、backend/app/api/、backend/app/schemas/、alembic/versions/、tests/ | 原始规则语义保留；注入、伪引用、可选维度及修复预算可验证（V1-31） |
| P3-02 | Judge Trust Center | P3-01；界面与后端在契约冻结后并行 | 独立标注、裁决、冻结分区，将校准任务复用为 judge-only Run，产出 holdout 同意率和信任状态并展示 | backend/app/api/、backend/app/schemas/、backend/app/domain/、backend/app/db/、backend/app/worker/、alembic/versions/、frontend/、tests/ | 同一候选批次金标可独立重算，冻结标签与版本能回链，缺证据或不可信清晰可见（V1-31、V1-33） |
| P3-03 | 发布门禁、复核和 CI 读取 | P3-02 | 实现政策 revision、终态配对与统计、异步报告、人工复核、CI 最小令牌和报告页面 | backend/app/api/、backend/app/schemas/、backend/app/domain/、backend/app/db/、backend/app/worker/、alembic/versions/、frontend/、tests/、scripts/ | 三态报告和 evidence 可独立核对，CI 只放行 allowed，审批审计和令牌撤销通过（V1-32、V1-33） |
| P3-04 | 失败转回归 | P2-06；可与 P3-02/03 并行 | 在 Failure Inspector 添加脱敏并确认后提升为草稿的流程，保存原失败来源并防重复 | backend/app/api/、backend/app/schemas/、backend/app/domain/、backend/app/db/、alembic/versions/、frontend/、tests/ | 重复无重复行，冲突有明确提示，确认后可发布新版本，历史可查（V1-33） |
| P4-01 | Agent Contract 与 Tool Registry | P3 通过 | 实现版本化 DSL、注册 LangGraph 图和只读工具、权限和最大步数，将可重复夹具接入 Worker | backend/app/agents/、backend/app/adapters/、backend/app/evaluation/、backend/app/domain/、backend/app/db/、backend/app/api/、backend/app/schemas/、backend/app/worker/、alembic/versions/、tests/、锁文件 | 已知路径、错参、顺序、禁用工具和缺证据可验，评分独立于图（V1-41） |
| P4-02 | Agent Trace 与契约配置 UI | P4-01 API 冻结后可并行；验收依赖 P4-01 | 持久化有效 Attempt 的 Tool Call，前端 Advanced 契约选择、Trace 时间线及首差证据 | backend/app/api/、backend/app/schemas/、backend/app/domain/、backend/app/db/、alembic/versions/、frontend/、tests/ | 从 Agent Run 失败项按尝试查看脱敏轨迹，读权限、缺失和错误状态正确（V1-42） |
| P4-03 | Agent 指标与报告衔接 | P4-01、P4-02 | 配对口径包含契约版本，从评测独立重算任务完成率、工具准确率和召回并接报告 | backend/app/evaluation/、backend/app/domain/、backend/app/schemas/、frontend/、tests/ | 工具指标、旧快照、不可比和零分母在报告与页面一致（V1-41、V1-42） |
| P5-01 | HTTPS 部署、监控和告警 | P4 完成、域名和运维审批 | 部署经审查镜像，核验 Caddy TLS、SSE、监控、日志和只读探针；隔离 DB/Redis | Dockerfile、docker-compose.yml、Caddyfile、.github/workflows/、scripts/、运维配置、docs/08-deployment.md、tests/ | 预发完成完整真实流程，队列和 SLA 告警可验证，正式切换需审查（V1-51） |
| P5-02 | 备份、恢复与安全演练 | P5-01 | 执行隔离恢复、凭据轮换和断连回滚；记录权限、RPO/RTO、对账、处理人与运行手册 | scripts/、tests/、.github/workflows/、docs/08-deployment.md、docs/09-development-progress.md | 恢复丢失 broker 的非终态工作和固定版本，产生脱敏可复查记录（V1-51） |
| P5-03 | 性能基准和正式上线验收 | P5-01 可先压测；发布依赖 P5-02 | 构造约定的 100,000 项负载，复测 Web Vitals、API P95、SSE 和 Worker；留存实证与瓶颈 | scripts/、tests/e2e/、tests/integration/、docs/06-test-plan.md、docs/09-development-progress.md | 在 4 vCPU、8 GB 环境按所有预算测量，目标未达如实记录并阻断发布验收（V1-52） |

## 每阶段用户验收

| 阶段 | 可运行的退出演示 | 证据 |
| --- | --- | --- |
| P1 | 在本机同源登录、访问有权空间、导入并发布数据，重启后可读 | V1-11–14 与 CI 产物 |
| P2 | 浏览器用真实模型创建异步评测、察看进度、对比并检查失败，导出清单 | V1-21–24 与获批真实调用样本 |
| P3 | 对独立金标校准 Judge，比较基线并审查门禁，将失败证据提升为草稿 | V1-31–33 与可复算报告 |
| P4 | 使用 Agent Contract 验证用例，从失败打开轨迹和契约差异 | V1-41–42 与复算指标 |
| P5 | 在已批准 HTTPS 地址运行，并演示可警报、可回退和可验证恢复 | V1-51–52 与测量／演练记录 |

覆写一次性初始化脚本、盲加业务文件、只通过 Mock、用文档性判断替代验收均不能作为退出。命令和验收入口见 [测试计划](06-test-plan.md)、[部署](08-deployment.md)。每项任务的可复制指令见 [Vibe Coding Prompts](11-vibe-coding-prompts.md)。
