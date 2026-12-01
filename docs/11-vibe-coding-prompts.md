# 11 v1.0 Vibe Coding Prompts

**P0 等待人工审查。** 共有 20 份，收到任务授权后，每次复制一份到独立会话。下列路径是实施建议范围，实际授权以当次工单为准。未获得批准时只讨论方案，不自动从 P0 进入 P1。任务依赖及退出条件见 [实施任务](10-implementation-tasks.md)。

## P1-01 工作空间迁移和资源隔离

```text
当前仓库 xiaoyuer128/llm-agent-evaluation-platform，基线 v1.0。只完成 P1-01 工作空间迁移和资源隔离。
前置 P0 人工批准。先检查当前 Git 与对应交付证据，保留用户改动。
阅读 AGENTS.md、docs/10-implementation-tasks.md P1-01、docs/06-test-plan.md V1-12 及 docs 中编号 03、04、05、08、12 的相关章节。
目标与步骤 为既有五表迁移工作空间并新增身份表；对齐已有数据集和模型路由、事务及 cursor。先梳理既有代码及契约，确定实现路径，再补测试和可运行的验收入口。
允许范围 alembic/versions/、backend/app/db/、backend/app/domain/、backend/app/api/、backend/app/schemas/、tests/integration/、tests/api/。扩大范围前说明原因并等待同意。
技术约束 保留 /api/v1 现有资源路径和不可变发布。任何资源、会话、游标和角色在服务端按工作空间验证。
验证 uv run --locked ruff check .、pytest 测试、隔离库 Alembic upgrade；如有 UI 跑 TypeScript/build/Playwright，Compose 运行 config 和验收。
完成条件 从空库及 M1-07 快照升级，checksum、审计、引用一致；组合 FK 与跨空间路径测试通过。关联用例 V1-12。
禁止改动无关阶段、虚构测试、只提交占位模块或在测试前推送。涉及 API/DB/权限变更按 AGENTS.md 确认。
汇报任务状态、前置证据、文件、契约决定、实际命令及通过/失败/未运行、风险、提交和推送状态。
```

## P1-02 本地账号、会话和成员授权

```text
当前仓库 xiaoyuer128/llm-agent-evaluation-platform，基线 v1.0。只完成 P1-02 本地账号、会话和成员授权。
前置 P1-01。先检查当前 Git 与对应交付证据，保留用户改动。
阅读 AGENTS.md、docs/10-implementation-tasks.md P1-02、docs/06-test-plan.md V1-11 及 docs 中编号 03、04、05、08、12 的相关章节。
目标与步骤 实现 CLI 账号初始化、Argon2id、会话、Origin/CSRF、工作空间成员、限流及撤销；生产 fail closed。先梳理既有代码及契约，确定实现路径，再补测试和可运行的验收入口。
允许范围 backend/app/core/、backend/app/api/、backend/app/domain/、backend/app/db/、backend/app/schemas/、scripts/、tests/、pyproject.toml、uv.lock。扩大范围前说明原因并等待同意。
技术约束 保留 /api/v1 现有资源路径和不可变发布。任何资源、会话、游标和角色在服务端按工作空间验证。
验证 uv run --locked ruff check .、pytest 测试、隔离库 Alembic upgrade；如有 UI 跑 TypeScript/build/Playwright，Compose 运行 config 和验收。
完成条件 两个账号分别验证登录、角色、会话撤销、跨空间、最后管理员与审计。关联用例 V1-11。
禁止改动无关阶段、虚构测试、只提交占位模块或在测试前推送。涉及 API/DB/权限变更按 AGENTS.md 确认。
汇报任务状态、前置证据、文件、契约决定、实际命令及通过/失败/未运行、风险、提交和推送状态。
```

## P1-03 Vue 壳和数据集工作台

```text
当前仓库 xiaoyuer128/llm-agent-evaluation-platform，基线 v1.0。只完成 P1-03 Vue 壳和数据集工作台。
前置 P1-01、P1-02 的 OpenAPI 和样例先冻结；最终联调依赖 P1-02。先检查当前 Git 与对应交付证据，保留用户改动。
阅读 AGENTS.md、docs/10-implementation-tasks.md P1-03、docs/06-test-plan.md V1-13 及 docs 中编号 03、04、05、08、12 的相关章节。
目标与步骤 创建 Vue 工作区、登录和导航；数据集列表／版本、dry run、导入、发布、归档，Settings 提供 Fake 配置及成员入口。先梳理既有代码及契约，确定实现路径，再补测试和可运行的验收入口。
允许范围 frontend/、tests/e2e/。扩大范围前说明原因并等待同意。
技术约束 保留 /api/v1 现有资源路径和不可变发布。任何资源、会话、游标和角色在服务端按工作空间验证。
验证 uv run --locked ruff check .、pytest 测试、隔离库 Alembic upgrade；如有 UI 跑 TypeScript/build/Playwright，Compose 运行 config 和验收。
完成条件 浏览器完成登录、角色切换、导入发布与错误恢复；键盘和空态可继续。关联用例 V1-13。
禁止改动无关阶段、虚构测试、只提交占位模块或在测试前推送。涉及 API/DB/权限变更按 AGENTS.md 确认。
汇报任务状态、前置证据、文件、契约决定、实际命令及通过/失败/未运行、风险、提交和推送状态。
```

## P1-04 Compose 交付和 CI

```text
当前仓库 xiaoyuer128/llm-agent-evaluation-platform，基线 v1.0。只完成 P1-04 Compose 交付和 CI。
前置 P1-02、P1-03；构建可与 UI 联调并行。先检查当前 Git 与对应交付证据，保留用户改动。
阅读 AGENTS.md、docs/10-implementation-tasks.md P1-04、docs/06-test-plan.md V1-12、V1-14 及 docs 中编号 03、04、05、08、12 的相关章节。
目标与步骤 构建前后端镜像，Caddy 同源，迁移 one-shot，增加真实 PostgreSQL 契约及浏览器流水线。先梳理既有代码及契约，确定实现路径，再补测试和可运行的验收入口。
允许范围 Dockerfile、docker-compose.yml、.env.example、Caddyfile、frontend/ 构建入口、.github/workflows/、scripts/、tests/。扩大范围前说明原因并等待同意。
技术约束 保留 /api/v1 现有资源路径和不可变发布。任何资源、会话、游标和角色在服务端按工作空间验证。
验证 uv run --locked ruff check .、pytest 测试、隔离库 Alembic upgrade；如有 UI 跑 TypeScript/build/Playwright，Compose 运行 config 和验收。
完成条件 空环境一键启动，数据库重启确认命名卷、快照升级，CI 给出真实记录。关联用例 V1-12、V1-14。
禁止改动无关阶段、虚构测试、只提交占位模块或在测试前推送。涉及 API/DB/权限变更按 AGENTS.md 确认。
汇报任务状态、前置证据、文件、契约决定、实际命令及通过/失败/未运行、风险、提交和推送状态。
```

## P2-01 模型、凭据、Prompt 与评分 Profile

```text
当前仓库 xiaoyuer128/llm-agent-evaluation-platform，基线 v1.0。只完成 P2-01 模型、凭据、Prompt 与评分 Profile。
前置 P1-04。先检查当前 Git 与对应交付证据，保留用户改动。
阅读 AGENTS.md、docs/10-implementation-tasks.md P2-01、docs/06-test-plan.md V1-22 及 docs 中编号 03、04、05、07、12 的相关章节。
目标与步骤 实现受控 Endpoint、离线加密管理、价格版本、Prompt/规则 Profile、内置 Quick 模板，服务端校验和审计。先梳理既有代码及契约，确定实现路径，再补测试和可运行的验收入口。
允许范围 backend/app/core/、backend/app/api/、backend/app/schemas/、backend/app/domain/、backend/app/db/、alembic/versions/、scripts/、tests/、锁文件及部署密钥声明。扩大范围前说明原因并等待同意。
技术约束 同步 SQLAlchemy；Celery 一项一任务、PostgreSQL 为事实源；任何模型 I/O 在事务外。失败、低分、缺用量三态保持。
验证 uv run --locked ruff check .、pytest 对应 unit/API/真实 PG；UI 跑 Playwright；真实模型只运行审批场景，另报覆盖。
完成条件 管理员能创建真实模型配置引用，凭据无明文泄露；模板不可变，跨空间引用被拒。关联用例 V1-22。
禁止改动无关阶段、虚构测试、只提交占位模块或在测试前推送。涉及 API/DB/权限变更按 AGENTS.md 确认。
汇报任务状态、前置证据、文件、契约决定、实际命令及通过/失败/未运行、风险、提交和推送状态。
```

## P2-02 运行 API、Manifest 与可靠调度

```text
当前仓库 xiaoyuer128/llm-agent-evaluation-platform，基线 v1.0。只完成 P2-02 运行 API、Manifest 与可靠调度。
前置 P2-01 的模型和 Profile 契约；集成依赖 P2-01。先检查当前 Git 与对应交付证据，保留用户改动。
阅读 AGENTS.md、docs/10-implementation-tasks.md P2-02、docs/06-test-plan.md V1-21、V1-24 及 docs 中编号 03、04、05、07、12 的相关章节。
目标与步骤 提交/列表/取消、Manifest 和批量持久化；用 Fake 验证 Outbox、lease、限次派发、Attempt、恢复与最终计数。先梳理既有代码及契约，确定实现路径，再补测试和可运行的验收入口。
允许范围 backend/app/api/、backend/app/schemas/、backend/app/domain/、backend/app/db/、backend/app/worker/、alembic/versions/、docker-compose.yml、tests/。扩大范围前说明原因并等待同意。
技术约束 同步 SQLAlchemy；Celery 一项一任务、PostgreSQL 为事实源；任何模型 I/O 在事务外。失败、低分、缺用量三态保持。
验证 uv run --locked ruff check .、pytest 对应 unit/API/真实 PG；UI 跑 Playwright；真实模型只运行审批场景，另报覆盖。
完成条件 同键并发仅一 Run，Manifest 可重算，断连、重投、SIGKILL、过期及取消保持结果唯一。关联用例 V1-21、V1-24。
禁止改动无关阶段、虚构测试、只提交占位模块或在测试前推送。涉及 API/DB/权限变更按 AGENTS.md 确认。
汇报任务状态、前置证据、文件、契约决定、实际命令及通过/失败/未运行、风险、提交和推送状态。
```

## P2-03 真实模型执行和成本台账

```text
当前仓库 xiaoyuer128/llm-agent-evaluation-platform，基线 v1.0。只完成 P2-03 真实模型执行和成本台账。
前置 P2-01、P2-02。先检查当前 Git 与对应交付证据，保留用户改动。
阅读 AGENTS.md、docs/10-implementation-tasks.md P2-03、docs/06-test-plan.md V1-22 及 docs 中编号 03、04、05、07、12 的相关章节。
目标与步骤 实现 OpenAI 兼容 HTTPX 适配器、严格出站许可、Provider 按 endpoint 限制、持久化预留与结算；Fake 保持可重复。先梳理既有代码及契约，确定实现路径，再补测试和可运行的验收入口。
允许范围 backend/app/adapters/、backend/app/core/、backend/app/domain/、backend/app/db/、backend/app/worker/、alembic/versions/、tests/。扩大范围前说明原因并等待同意。
技术约束 同步 SQLAlchemy；Celery 一项一任务、PostgreSQL 为事实源；任何模型 I/O 在事务外。失败、低分、缺用量三态保持。
验证 uv run --locked ruff check .、pytest 对应 unit/API/真实 PG；UI 跑 Playwright；真实模型只运行审批场景，另报覆盖。
完成条件 用 stub 演练可重试和不可重试错误、费用竞态、超时未知；获批小样本完成真实调用。关联用例 V1-22。
禁止改动无关阶段、虚构测试、只提交占位模块或在测试前推送。涉及 API/DB/权限变更按 AGENTS.md 确认。
汇报任务状态、前置证据、文件、契约决定、实际命令及通过/失败/未运行、风险、提交和推送状态。
```

## P2-04 进度、投影和读取 API

```text
当前仓库 xiaoyuer128/llm-agent-evaluation-platform，基线 v1.0。只完成 P2-04 进度、投影和读取 API。
前置 P2-02；用量相关集成依赖 P2-03。先检查当前 Git 与对应交付证据，保留用户改动。
阅读 AGENTS.md、docs/10-implementation-tasks.md P2-04、docs/06-test-plan.md V1-23、V1-24 及 docs 中编号 03、04、05、07、12 的相关章节。
目标与步骤 从状态和用量生成 Summary/Overview、对比页、Item/Manifest 并实现 SSE 回查、授权和缓存降级。先梳理既有代码及契约，确定实现路径，再补测试和可运行的验收入口。
允许范围 backend/app/api/、backend/app/schemas/、backend/app/domain/、backend/app/db/、backend/app/worker/、alembic/versions/、Caddyfile、tests/。扩大范围前说明原因并等待同意。
技术约束 同步 SQLAlchemy；Celery 一项一任务、PostgreSQL 为事实源；任何模型 I/O 在事务外。失败、低分、缺用量三态保持。
验证 uv run --locked ruff check .、pytest 对应 unit/API/真实 PG；UI 跑 Playwright；真实模型只运行审批场景，另报覆盖。
完成条件 契约、零值/未知、断线重连、撤权、游标及 1000 项读取可对账。关联用例 V1-23、V1-24。
禁止改动无关阶段、虚构测试、只提交占位模块或在测试前推送。涉及 API/DB/权限变更按 AGENTS.md 确认。
汇报任务状态、前置证据、文件、契约决定、实际命令及通过/失败/未运行、风险、提交和推送状态。
```

## P2-05 Quick/Advanced 和结果诊断 UI

```text
当前仓库 xiaoyuer128/llm-agent-evaluation-platform，基线 v1.0。只完成 P2-05 Quick/Advanced 和结果诊断 UI。
前置 P2 API 契约及 fixture 冻结后可并行；集成依赖 P2-03、P2-04。先检查当前 Git 与对应交付证据，保留用户改动。
阅读 AGENTS.md、docs/10-implementation-tasks.md P2-05、docs/06-test-plan.md V1-23、V1-24 及 docs 中编号 03、04、05、07、12 的相关章节。
目标与步骤 完成 Wizard、Overview、Run Detail、并排对比及 Failure Inspector，处理幂等、SSE、遮罩和锚点恢复。先梳理既有代码及契约，确定实现路径，再补测试和可运行的验收入口。
允许范围 frontend/、tests/e2e/。扩大范围前说明原因并等待同意。
技术约束 同步 SQLAlchemy；Celery 一项一任务、PostgreSQL 为事实源；任何模型 I/O 在事务外。失败、低分、缺用量三态保持。
验证 uv run --locked ruff check .、pytest 对应 unit/API/真实 PG；UI 跑 Playwright；真实模型只运行审批场景，另报覆盖。
完成条件 浏览器启动评测自动进运行页，可用键盘完成行内→侧栏→原位置，区分低分、失败和不可用。关联用例 V1-23、V1-24。
禁止改动无关阶段、虚构测试、只提交占位模块或在测试前推送。涉及 API/DB/权限变更按 AGENTS.md 确认。
汇报任务状态、前置证据、文件、契约决定、实际命令及通过/失败/未运行、风险、提交和推送状态。
```

## P2-06 首轮正式 LLM 评测验收

```text
当前仓库 xiaoyuer128/llm-agent-evaluation-platform，基线 v1.0。只完成 P2-06 首轮正式 LLM 评测验收。
前置 P2-01 至 P2-05。先检查当前 Git 与对应交付证据，保留用户改动。
阅读 AGENTS.md、docs/10-implementation-tasks.md P2-06、docs/06-test-plan.md V1-22、V1-23、V1-24 及 docs 中编号 03、04、05、07、12 的相关章节。
目标与步骤 用已批准的真实模型和小样本走端到端；保存 Manifest、运行与成本复算证据，记录性能基础盘。先梳理既有代码及契约，确定实现路径，再补测试和可运行的验收入口。
允许范围 tests/e2e/、tests/integration/、scripts/、docs/09-development-progress.md。扩大范围前说明原因并等待同意。
技术约束 同步 SQLAlchemy；Celery 一项一任务、PostgreSQL 为事实源；任何模型 I/O 在事务外。失败、低分、缺用量三态保持。
验证 uv run --locked ruff check .、pytest 对应 unit/API/真实 PG；UI 跑 Playwright；真实模型只运行审批场景，另报覆盖。
完成条件 真实调用与 Fake 分开记录；首次用户试验结果、浏览器、对比和成本可复核；失败如实标注。关联用例 V1-22、V1-23、V1-24。
禁止改动无关阶段、虚构测试、只提交占位模块或在测试前推送。涉及 API/DB/权限变更按 AGENTS.md 确认。
汇报任务状态、前置证据、文件、契约决定、实际命令及通过/失败/未运行、风险、提交和推送状态。
```

## P3-01 版本化 Rubric 与 Judge 执行

```text
当前仓库 xiaoyuer128/llm-agent-evaluation-platform，基线 v1.0。只完成 P3-01 版本化 Rubric 与 Judge 执行。
前置 P2-06。先检查当前 Git 与对应交付证据，保留用户改动。
阅读 AGENTS.md、docs/10-implementation-tasks.md P3-01、docs/06-test-plan.md V1-31 及 docs 中编号 04、05、07、12 的相关章节。
目标与步骤 扩充 Profile、结构化 Judge 输出，阶段隔离、候选工件复用、用量、评分证据与候选注入防护。先梳理既有代码及契约，确定实现路径，再补测试和可运行的验收入口。
允许范围 backend/app/evaluation/、backend/app/adapters/、backend/app/domain/、backend/app/db/、backend/app/worker/、backend/app/api/、backend/app/schemas/、alembic/versions/、tests/。扩大范围前说明原因并等待同意。
技术约束 以实际冻结版本、独立盲验和可回链证据驱动结论。候选输出不可信，复核不得覆盖机器判定。
验证 uv run --locked ruff check .、pytest 相应 domain/API/integration；用独立金标和 Playwright 检查用户流程。
完成条件 原始规则语义保留；注入、伪引用、可选维度及修复预算可验证。关联用例 V1-31。
禁止改动无关阶段、虚构测试、只提交占位模块或在测试前推送。涉及 API/DB/权限变更按 AGENTS.md 确认。
汇报任务状态、前置证据、文件、契约决定、实际命令及通过/失败/未运行、风险、提交和推送状态。
```

## P3-02 Judge Trust Center

```text
当前仓库 xiaoyuer128/llm-agent-evaluation-platform，基线 v1.0。只完成 P3-02 Judge Trust Center。
前置 P3-01；界面与后端在契约冻结后并行。先检查当前 Git 与对应交付证据，保留用户改动。
阅读 AGENTS.md、docs/10-implementation-tasks.md P3-02、docs/06-test-plan.md V1-31、V1-33 及 docs 中编号 04、05、07、12 的相关章节。
目标与步骤 独立标注、裁决、冻结分区，将校准任务复用为 judge-only Run，产出 holdout 同意率和信任状态并展示。先梳理既有代码及契约，确定实现路径，再补测试和可运行的验收入口。
允许范围 backend/app/api/、backend/app/schemas/、backend/app/domain/、backend/app/db/、backend/app/worker/、alembic/versions/、frontend/、tests/。扩大范围前说明原因并等待同意。
技术约束 以实际冻结版本、独立盲验和可回链证据驱动结论。候选输出不可信，复核不得覆盖机器判定。
验证 uv run --locked ruff check .、pytest 相应 domain/API/integration；用独立金标和 Playwright 检查用户流程。
完成条件 同一候选批次金标可独立重算，冻结标签与版本能回链，缺证据或不可信清晰可见。关联用例 V1-31、V1-33。
禁止改动无关阶段、虚构测试、只提交占位模块或在测试前推送。涉及 API/DB/权限变更按 AGENTS.md 确认。
汇报任务状态、前置证据、文件、契约决定、实际命令及通过/失败/未运行、风险、提交和推送状态。
```

## P3-03 发布门禁、复核和 CI 读取

```text
当前仓库 xiaoyuer128/llm-agent-evaluation-platform，基线 v1.0。只完成 P3-03 发布门禁、复核和 CI 读取。
前置 P3-02。先检查当前 Git 与对应交付证据，保留用户改动。
阅读 AGENTS.md、docs/10-implementation-tasks.md P3-03、docs/06-test-plan.md V1-32、V1-33 及 docs 中编号 04、05、07、12 的相关章节。
目标与步骤 实现政策 revision、终态配对与统计、异步报告、人工复核、CI 最小令牌和报告页面。先梳理既有代码及契约，确定实现路径，再补测试和可运行的验收入口。
允许范围 backend/app/api/、backend/app/schemas/、backend/app/domain/、backend/app/db/、backend/app/worker/、alembic/versions/、frontend/、tests/、scripts/。扩大范围前说明原因并等待同意。
技术约束 以实际冻结版本、独立盲验和可回链证据驱动结论。候选输出不可信，复核不得覆盖机器判定。
验证 uv run --locked ruff check .、pytest 相应 domain/API/integration；用独立金标和 Playwright 检查用户流程。
完成条件 三态报告和 evidence 可独立核对，CI 只放行 allowed，审批审计和令牌撤销通过。关联用例 V1-32、V1-33。
禁止改动无关阶段、虚构测试、只提交占位模块或在测试前推送。涉及 API/DB/权限变更按 AGENTS.md 确认。
汇报任务状态、前置证据、文件、契约决定、实际命令及通过/失败/未运行、风险、提交和推送状态。
```

## P3-04 失败转回归

```text
当前仓库 xiaoyuer128/llm-agent-evaluation-platform，基线 v1.0。只完成 P3-04 失败转回归。
前置 P2-06；可与 P3-02/03 并行。先检查当前 Git 与对应交付证据，保留用户改动。
阅读 AGENTS.md、docs/10-implementation-tasks.md P3-04、docs/06-test-plan.md V1-33 及 docs 中编号 04、05、07、12 的相关章节。
目标与步骤 在 Failure Inspector 添加脱敏并确认后提升为草稿的流程，保存原失败来源并防重复。先梳理既有代码及契约，确定实现路径，再补测试和可运行的验收入口。
允许范围 backend/app/api/、backend/app/schemas/、backend/app/domain/、backend/app/db/、alembic/versions/、frontend/、tests/。扩大范围前说明原因并等待同意。
技术约束 以实际冻结版本、独立盲验和可回链证据驱动结论。候选输出不可信，复核不得覆盖机器判定。
验证 uv run --locked ruff check .、pytest 相应 domain/API/integration；用独立金标和 Playwright 检查用户流程。
完成条件 重复无重复行，冲突有明确提示，确认后可发布新版本，历史可查。关联用例 V1-33。
禁止改动无关阶段、虚构测试、只提交占位模块或在测试前推送。涉及 API/DB/权限变更按 AGENTS.md 确认。
汇报任务状态、前置证据、文件、契约决定、实际命令及通过/失败/未运行、风险、提交和推送状态。
```

## P4-01 Agent Contract 与 Tool Registry

```text
当前仓库 xiaoyuer128/llm-agent-evaluation-platform，基线 v1.0。只完成 P4-01 Agent Contract 与 Tool Registry。
前置 P3 通过。先检查当前 Git 与对应交付证据，保留用户改动。
阅读 AGENTS.md、docs/10-implementation-tasks.md P4-01、docs/06-test-plan.md V1-41 及 docs 中编号 03、04、05、07、12 的相关章节。
目标与步骤 实现版本化 DSL、注册 LangGraph 图和只读工具、权限和最大步数，将可重复夹具接入 Worker。先梳理既有代码及契约，确定实现路径，再补测试和可运行的验收入口。
允许范围 backend/app/agents/、backend/app/adapters/、backend/app/evaluation/、backend/app/domain/、backend/app/db/、backend/app/api/、backend/app/schemas/、backend/app/worker/、alembic/versions/、tests/、锁文件。扩大范围前说明原因并等待同意。
技术约束 使用代码注册的图与只读夹具，禁止任意脚本、真实写工具和跨空间证据。评分在图外。
验证 uv run --locked ruff check .、pytest 工具夹具/权限/集成；用 Playwright 验证轨迹交互与无权限。
完成条件 已知路径、错参、顺序、禁用工具和缺证据可验，评分独立于图。关联用例 V1-41。
禁止改动无关阶段、虚构测试、只提交占位模块或在测试前推送。涉及 API/DB/权限变更按 AGENTS.md 确认。
汇报任务状态、前置证据、文件、契约决定、实际命令及通过/失败/未运行、风险、提交和推送状态。
```

## P4-02 Agent Trace 与契约配置 UI

```text
当前仓库 xiaoyuer128/llm-agent-evaluation-platform，基线 v1.0。只完成 P4-02 Agent Trace 与契约配置 UI。
前置 P4-01 API 冻结后可并行；验收依赖 P4-01。先检查当前 Git 与对应交付证据，保留用户改动。
阅读 AGENTS.md、docs/10-implementation-tasks.md P4-02、docs/06-test-plan.md V1-42 及 docs 中编号 03、04、05、07、12 的相关章节。
目标与步骤 持久化有效 Attempt 的 Tool Call，前端 Advanced 契约选择、Trace 时间线及首差证据。先梳理既有代码及契约，确定实现路径，再补测试和可运行的验收入口。
允许范围 backend/app/api/、backend/app/schemas/、backend/app/domain/、backend/app/db/、alembic/versions/、frontend/、tests/。扩大范围前说明原因并等待同意。
技术约束 使用代码注册的图与只读夹具，禁止任意脚本、真实写工具和跨空间证据。评分在图外。
验证 uv run --locked ruff check .、pytest 工具夹具/权限/集成；用 Playwright 验证轨迹交互与无权限。
完成条件 从 Agent Run 失败项按尝试查看脱敏轨迹，读权限、缺失和错误状态正确。关联用例 V1-42。
禁止改动无关阶段、虚构测试、只提交占位模块或在测试前推送。涉及 API/DB/权限变更按 AGENTS.md 确认。
汇报任务状态、前置证据、文件、契约决定、实际命令及通过/失败/未运行、风险、提交和推送状态。
```

## P4-03 Agent 指标与报告衔接

```text
当前仓库 xiaoyuer128/llm-agent-evaluation-platform，基线 v1.0。只完成 P4-03 Agent 指标与报告衔接。
前置 P4-01、P4-02。先检查当前 Git 与对应交付证据，保留用户改动。
阅读 AGENTS.md、docs/10-implementation-tasks.md P4-03、docs/06-test-plan.md V1-41、V1-42 及 docs 中编号 03、04、05、07、12 的相关章节。
目标与步骤 配对口径包含契约版本，从评测独立重算任务完成率、工具准确率和召回并接报告。先梳理既有代码及契约，确定实现路径，再补测试和可运行的验收入口。
允许范围 backend/app/evaluation/、backend/app/domain/、backend/app/schemas/、frontend/、tests/。扩大范围前说明原因并等待同意。
技术约束 使用代码注册的图与只读夹具，禁止任意脚本、真实写工具和跨空间证据。评分在图外。
验证 uv run --locked ruff check .、pytest 工具夹具/权限/集成；用 Playwright 验证轨迹交互与无权限。
完成条件 工具指标、旧快照、不可比和零分母在报告与页面一致。关联用例 V1-41、V1-42。
禁止改动无关阶段、虚构测试、只提交占位模块或在测试前推送。涉及 API/DB/权限变更按 AGENTS.md 确认。
汇报任务状态、前置证据、文件、契约决定、实际命令及通过/失败/未运行、风险、提交和推送状态。
```

## P5-01 HTTPS 部署、监控和告警

```text
当前仓库 xiaoyuer128/llm-agent-evaluation-platform，基线 v1.0。只完成 P5-01 HTTPS 部署、监控和告警。
前置 P4 完成、域名和运维审批。先检查当前 Git 与对应交付证据，保留用户改动。
阅读 AGENTS.md、docs/10-implementation-tasks.md P5-01、docs/06-test-plan.md V1-51 及 docs 中编号 03、06、08、09 的相关章节。
目标与步骤 部署经审查镜像，核验 Caddy TLS、SSE、监控、日志和只读探针；隔离 DB/Redis。先梳理既有代码及契约，确定实现路径，再补测试和可运行的验收入口。
允许范围 Dockerfile、docker-compose.yml、Caddyfile、.github/workflows/、scripts/、运维配置、docs/08-deployment.md、tests/。扩大范围前说明原因并等待同意。
技术约束 所有容量和 SLO 作为待验证目标，生产动作、真实模型调用、外发和破坏性演练遵守人授范围。
验证 运行本阶段约定的 Compose、TLS、备份恢复或浏览器/HTTP 负载检查；记录完整命令、环境、样本及结果。
完成条件 预发完成完整真实流程，队列和 SLA 告警可验证，正式切换需审查。关联用例 V1-51。
禁止改动无关阶段、虚构测试、只提交占位模块或在测试前推送。涉及 API/DB/权限变更按 AGENTS.md 确认。
汇报任务状态、前置证据、文件、契约决定、实际命令及通过/失败/未运行、风险、提交和推送状态。
```

## P5-02 备份、恢复与安全演练

```text
当前仓库 xiaoyuer128/llm-agent-evaluation-platform，基线 v1.0。只完成 P5-02 备份、恢复与安全演练。
前置 P5-01。先检查当前 Git 与对应交付证据，保留用户改动。
阅读 AGENTS.md、docs/10-implementation-tasks.md P5-02、docs/06-test-plan.md V1-51 及 docs 中编号 03、06、08、09 的相关章节。
目标与步骤 执行隔离恢复、凭据轮换和断连回滚；记录权限、RPO/RTO、对账、处理人与运行手册。先梳理既有代码及契约，确定实现路径，再补测试和可运行的验收入口。
允许范围 scripts/、tests/、.github/workflows/、docs/08-deployment.md、docs/09-development-progress.md。扩大范围前说明原因并等待同意。
技术约束 所有容量和 SLO 作为待验证目标，生产动作、真实模型调用、外发和破坏性演练遵守人授范围。
验证 运行本阶段约定的 Compose、TLS、备份恢复或浏览器/HTTP 负载检查；记录完整命令、环境、样本及结果。
完成条件 恢复丢失 broker 的非终态工作和固定版本，产生脱敏可复查记录。关联用例 V1-51。
禁止改动无关阶段、虚构测试、只提交占位模块或在测试前推送。涉及 API/DB/权限变更按 AGENTS.md 确认。
汇报任务状态、前置证据、文件、契约决定、实际命令及通过/失败/未运行、风险、提交和推送状态。
```

## P5-03 性能基准和正式上线验收

```text
当前仓库 xiaoyuer128/llm-agent-evaluation-platform，基线 v1.0。只完成 P5-03 性能基准和正式上线验收。
前置 P5-01 可先压测；发布依赖 P5-02。先检查当前 Git 与对应交付证据，保留用户改动。
阅读 AGENTS.md、docs/10-implementation-tasks.md P5-03、docs/06-test-plan.md V1-52 及 docs 中编号 03、06、08、09 的相关章节。
目标与步骤 构造约定的 100,000 项负载，复测 Web Vitals、API P95、SSE 和 Worker；留存实证与瓶颈。先梳理既有代码及契约，确定实现路径，再补测试和可运行的验收入口。
允许范围 scripts/、tests/e2e/、tests/integration/、docs/06-test-plan.md、docs/09-development-progress.md。扩大范围前说明原因并等待同意。
技术约束 所有容量和 SLO 作为待验证目标，生产动作、真实模型调用、外发和破坏性演练遵守人授范围。
验证 运行本阶段约定的 Compose、TLS、备份恢复或浏览器/HTTP 负载检查；记录完整命令、环境、样本及结果。
完成条件 在 4 vCPU、8 GB 环境按所有预算测量，目标未达如实记录并阻断发布验收。关联用例 V1-52。
禁止改动无关阶段、虚构测试、只提交占位模块或在测试前推送。涉及 API/DB/权限变更按 AGENTS.md 确认。
汇报任务状态、前置证据、文件、契约决定、实际命令及通过/失败/未运行、风险、提交和推送状态。
```
