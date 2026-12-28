# 11 Vibe Coding Prompts

**v1.1 路线细化，待人工审查。** 对应 [25 项任务](10-implementation-tasks.md)。前三份用于只读复核，其余 22 份供后续按任务单独授权。P1-03 核对已有工作台，P2-01 独立准备模型配置。P1-04 与 P2-02a 验收合入后才进入 P2-02b。复制一个代码块至仓库会话即可，按依赖选择任务，不连续执行。分支上的新契约须先经审查，任何 Prompt 都不授予付费调用或生产操作权限。

## P1-01

### Workspace 迁移与隔离

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P1-01 Workspace 迁移与隔离，前置 P0。
检查 git status、分支、远端基线和前置证据，保留已有修改。本项只读，区分已合并与审查中的证据。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P1-01、docs/06-test-plan.md 的 V1-11、V1-12 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　只核对已合并的 5406379 与当前树的迁移、仓储和授权测试。
范围　仅只读核验 Git、backend/、alembic/、tests/ 与验收记录。禁止修改仓库。
步骤　追踪 0001 升级至 0002 的数据回填、组合 FK、游标与五表审计，核查跨空间读写的负例。
约束　不重复生成迁移。若有缺口仅列文件、复现步骤和影响。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）。没有运行条件时分列历史记录与未验项。
通过条件　旧 UUID 和 checksum 不变，资源隔离与组合约束有 PostgreSQL 证据。
收尾　不提交、不合并。汇报 P1-01 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P1-02

### 账号、会话与成员授权审查

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P1-02 账号、会话与成员授权审查，前置 P1-01。
检查 git status、分支、远端基线和前置证据，保留已有修改。本项只读，区分已合并与审查中的证据。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P1-02、docs/06-test-plan.md 的 V1-11、V1-12 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　复核已合并 PR #4（49e09b7）的认证契约、迁移与验收记录。
范围　仅只读核验 Git、backend/、alembic/、tests/ 与验收记录。禁止修改仓库。
步骤　复查会话与开发 Bearer 互斥、Origin/CSRF、跨空间有效 admin、固定锁序、最后管理员和历史审计。
约束　不得代替负责人合并或用旧测试代替最新更改的验收。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）。没有运行条件时分列历史记录与未验项。
通过条件　认证、撤权、迁移回放有真实记录，说明 OpenAPI 样例与主线是否可供前端使用。
收尾　不提交、不合并。汇报 P1-02 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P1-03

### 登录与最小数据集工作台

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P1-03 登录与最小数据集工作台，前置 P1-02。
检查 git status、分支、远端 main 和 P1-03 最新 SHA。核对 codex/p1-03-dataset-workbench 的 03d824d 或后续修订与主线差异。若已合并则检查合入版本。只读复验，保留用户修改。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P1-03、docs/06-test-plan.md 的 V1-13 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　复验已有工作台的登录、选空间、导入和发布，确定能否交给 P1-04。
范围　只读 frontend/、tests/e2e/、既有 API 和验收记录。仅允许在隔离测试环境生成依赖、构建产物与测试数据。
步骤　对照 Session、Workspace 与数据集契约复查现有 Vue 工作台。按 frontend/README.md 使用 Node.js 22.22.0 和 npm 10.2.3。比对 frontend/public/tickets.jsonl 与 docs/07 样例，检查发布行数、checksum、深链和登出。
约束　不重建 Vue、不改代码、不合并，不用 Mock 或 Vite 联调证明 Caddy 已验收。仅用回环 PostgreSQL 17 独立 _test 库，错误与截图脱敏，禁止真实外发。
验证　根目录 uv sync --locked，配置独立 TEST_DATABASE_URL。在 frontend/ 运行 npm ci、npm run typecheck、npm run build，准备 Chromium 后运行 npm run e2e。缺少条件时区分未执行和失败，报告复现步骤。
通过条件　浏览器对接真实 API，预检不写入，换文件后重验，发布 10 条并核对 checksum。验证空空间、viewer、CSRF、撤权及迟到响应。
收尾　不提交、不合并。汇报 P1-03 状态、分支与 SHA、测试环境、命令、通过/失败/跳过、未验项、阻塞缺陷、证据和 Git 状态。修复须另获授权。停在本项。
```

## P1-04

### 同源启动与离线 CI

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P1-04 同源启动与离线 CI，前置 P1-03。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 P1-03 已验收并合入、路线与本项已获批准。缺少前提就停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P1-04、docs/06-test-plan.md 的 V1-12、V1-14 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　让新环境能启动现有应用，并自动跑无模型费用的基础回归。
范围　Dockerfile、docker-compose.yml、Caddyfile、.env.example、frontend/ 构建、.github/workflows/、scripts/、tests/。范围外先说明并等待确认。
步骤　制作 API 镜像和 Vue 静态包，Compose 编排 postgres、migrate、api、caddy。沿用已合入的前端锁文件和运行时。单独从 Caddy 验证深链、代理来源、Cookie、CSRF 和首次管理员，配置 GitHub Actions 的后端、前端及浏览器检查。
约束　迁移独立执行，禁止应用启动建表、公网数据库、付费密钥与生产部署。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）；按前端锁文件运行类型检查、构建及本任务的 Playwright 实端用例；docker compose config --quiet 及隔离栈联调。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　空库启动、旧库升级、重启保留数据，Caddy 同源登录和发布成功。提供真实 CI 运行，无记录则 V1-14 仍待验。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P1-04 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P2-01

### 真实模型配置与规则模板

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P2-01 真实模型配置与规则模板，前置 P1-02。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 v1.1 路线、上游合并和本项授权，缺少前提就报告并停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P2-01、docs/06-test-plan.md 的 V1-22 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　让管理员准备一个可追溯的真实端点配置和工单分类模板。
范围　backend/app/{core,api,schemas,db,domain}/、alembic/versions/、scripts/、tests/、.env.example、pyproject.toml、uv.lock。范围外先说明并等待确认。
步骤　无需等待前端合入。按 04 建配置相关表。主机 CLI 登记、轮换加密凭据和版本化价格，部署提供端点与空间上限。配置 API 只接收引用。冻结 Prompt A/B 和默认 A 的 exact_match 规则模板。保留 provider=fake 专用值，用测试密钥验证注册。列出 V1-25 所需外发审批项，不接入付费服务。
约束　不调用供应商，不从浏览器收密钥或 URL。密钥文件与备份分离，若需新依赖先确认。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）；隔离测试库做 Alembic 空库及存量升级、ORM 差异检查。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　能区分 Fake 与真实配置，读取模板和凭据元数据。旧修订不可变，禁用、跨空间引用、密文错配和日志脱敏有测试。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P2-01 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P2-02a

### Run 受理与不可变 Manifest

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P2-02a Run 受理与不可变 Manifest，前置 P2-01。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 v1.1 路线、上游合并和本项授权，缺少前提就报告并停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P2-02a、docs/06-test-plan.md 的 V1-21、V1-24 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　为一次单目标单次评测签发唯一 Run，保留所有复跑信息。
范围　backend/app/{api,schemas,domain,db}/、alembic/versions/、tests/。范围外先说明并等待确认。
步骤　只受理 Fake，拒绝多目标和多次重复。建组合外键约束同一 Run 的目标和同一发布版本的样本。校验发布版本和 Profile，按 Workspace、用户、幂等键在同一事务落 Run、Target、Item、摘要、Manifest 和 Outbox。返回 202 与 Location，提供取消请求。
约束　不在 API 调模型或直接投递，不宣称 queued 已完成。调度未验收前只在隔离环境测试。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）；隔离测试库做 Alembic 空库及存量升级、ORM 差异检查。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　10 个同键并发请求只写一个 Run，异体 409，回滚无孤儿。多目标或重复 422，错配组合 FK 被拒。Manifest 无秘密且可复算，撤权重放被拒。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P2-02a 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P2-02b

### 单样本调度与 Fake 故障恢复

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P2-02b 单样本调度与 Fake 故障恢复，前置 P1-04、P2-02a。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 v1.1 路线、上游合并和本项授权，缺少前提就报告并停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P2-02b、docs/06-test-plan.md 的 V1-21 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　让受理的 Fake Run 在中断、重投或取消后可对账。
范围　backend/app/{core,api,schemas,adapters,domain,db,worker}/、alembic/versions/、tests/、docker-compose.yml、.env.example、pyproject.toml、uv.lock。范围外先说明并等待确认。
步骤　接 Redis、Dispatcher 与 Celery prefork。按序号、数据库时钟与租约领取，短事务维护 Attempt、候选工件、规则证据和计数。实现有界退避、恢复扫描与取消收敛。
约束　遵循 Run → Item → Attempt/Usage 锁序。禁用无界重投，不把 Celery 结果库作为事实源，不接付费调用。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）；隔离测试库做 Alembic 空库及存量升级、ORM 差异检查；docker compose config --quiet 及隔离栈联调。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　真 broker 和 Worker 下演练停 Redis、丢失消息、重复投递、杀子进程、过期写回与取消竞态，最终结果唯一。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P2-02b 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P2-03

### 受控 HTTPX 适配与调用预算

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P2-03 受控 HTTPX 适配与调用预算，前置 P2-02b。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 v1.1 路线、上游合并和本项授权，缺少前提就报告并停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P2-03、docs/06-test-plan.md 的 V1-22 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　让候选 Worker 能按真实协议调用受控端点，先在 stub 上验证所有分支。
范围　backend/app/{core,api,schemas,adapters,domain,db,worker}/、alembic/versions/、tests/、docker-compose.yml、.env.example、pyproject.toml、uv.lock。范围外先说明并等待确认。
步骤　将 HTTPX 纳入运行依赖。在受控测试环境开放真实适配器，默认禁止外发。实现 POST /runs:estimate、提交重验、每次尝试前预留和结算。仅 Worker 解析授权引用，禁重定向、限制目标、并发及总时限，复用现有打分。
约束　不用真实密钥和网络供应商，不把未知填零，不让 SDK 自动增加调用，不把外部 I/O 包进事务。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）；隔离测试库做 Alembic 空库及存量升级、ORM 差异检查；docker compose config --quiet 及隔离栈联调。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　无开发依赖镜像可执行；预估无副作用。覆盖超限、并发争用、撤销、超时、429、非法响应、未知 usage 和重试记账。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P2-03 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P2-04

### 运行、样本与证据只读 API

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P2-04 运行、样本与证据只读 API，前置 P2-03。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 v1.1 路线、上游合并和本项授权，缺少前提就报告并停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P2-04、docs/06-test-plan.md 的 V1-23、V1-24 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　使浏览器可通过 GET 还原一次评测及其用量。
范围　backend/app/{api,schemas,domain,db,worker}/、tests/。范围外先说明并等待确认。
步骤　从 PostgreSQL 生成 Run 列表、详情、items 分页、含逐次 calls 的 ItemDetail 和无密钥 Manifest。用 progress_seq 和 provisional 标识进度与统计新鲜度，终态对账。
约束　不依赖 SSE、Overview、对比或 Judge，不在列表读取所有样本载荷。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　重试与取消后计数守恒，区分有证据的 0、失败 null 和费用未知。验证游标、viewer 脱敏、operator 详情、撤权与跨空间 404。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P2-04 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P2-05

### Quick 与结果诊断

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P2-05 Quick 与结果诊断，前置 P2-04。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 v1.1 路线、上游合并和本项授权，缺少前提就报告并停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P2-05、docs/06-test-plan.md 的 V1-23、V1-24 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　让用户从三个选择进入可回查的评测结果。
范围　frontend/、tests/e2e/。范围外先说明并等待确认。
步骤　只显示已发布版本、启用模型与规则模板。按保留的 provider=fake 区分演示，标明离线 stub 环境。显示实际 Prompt 版本、首轮估算及硬上限，显式确认后带幂等键启动。202 自动进入详情，每 5 秒轮询，支持取消、行内摘要、侧栏及 Manifest 下载。
约束　本项仅用 Fake 或 stub，不暗中切换 Fake，重试同一提交不换键，不开发 Advanced 和仪表盘。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　按前端锁文件运行类型检查、构建及本任务的 Playwright 实端用例。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　实端与受控 stub 演练重复点击、响应丢失、刷新恢复、撤权停轮询、焦点恢复、未知费用和技术失败。没有真实配置时明确提醒。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P2-05 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P2-06

### 首次真实模型验收

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P2-06 首次真实模型验收，前置 P2-05。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 v1.1 路线、上游合并和本项授权，缺少前提就报告并停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P2-06、docs/06-test-plan.md 的 V1-22、V1-25 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　留下一次从浏览器到真实模型再到逐项证据的可复核记录。
范围　tests/e2e/、tests/integration/、scripts/、docs/09-development-progress.md。范围外先说明并等待确认。
步骤　按 07 准备含 critical 的 10 条合成售后工单，按 06 的 V1-25 模板留证，核对已发布 checksum 和供应商、端点、模型、地区、数据范围、Token、币种与金额、调用次数授权。先离线预检，再用 Quick、Prompt A、一次重复、exact_match 跑一次。记录人工步骤与时间。
约束　未获批准只做离线准备并报告阻塞。失败保留现场，禁止换供应商、自动加预算、以演示代替联通或声称版本可发布。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）；按前端锁文件运行类型检查、构建及本任务的 Playwright 实端用例；仅在核对批准后按 V1-25 执行一次浏览器 live，勿另跑重复付费脚本。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　十项均有真实调用证明和可复算评分，含关键工单。脱敏留存 Run/Target、checksum、Manifest 摘要、用量覆盖、未知费用与浏览器证据。首次用户试验另计。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P2-06 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P2-07

### 基线与候选逐样本回归对比

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P2-07 基线与候选逐样本回归对比，前置 P2-06。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 v1.1 路线、上游合并和本项授权，缺少前提就报告并停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P2-07、docs/06-test-plan.md 的 V1-24、V1-26 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　让 QA 从两个单目标 Run 定位具体退化。
范围　backend/app/{api,schemas,domain,db}/、frontend/、tests/。范围外先说明并等待确认。
步骤　固定两侧数据和 Profile，只换 Prompt B 或模型。用受控夹具分别提交或选择已有终态。实现 GET /runs/{run_id}/comparison，按预期 case_key × repeat_no 对齐，基线在前。实现分页对比与双侧证据。展示两侧 hard_gate_failed，政策判定留给 P3-03a。
约束　对比请求无外发。第二次真实运行须在授权内，夹具结果与真实 A/B 分开报告。禁止用 UI 筛选子集决定发布。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）；按前端锁文件运行类型检查、构建及本任务的 Playwright 实端用例。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　复现改进、持平、退化、硬规则变化、缺失和技术失败。验证换基线游标、越权 404、不可比 409。记录两侧版本和唯一改动。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P2-07 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P3-03a

### 规则政策、配对与门禁报告

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P3-03a 规则政策、配对与门禁报告，前置 P2-07。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 v1.1 路线、上游合并和本项授权，缺少前提就报告并停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P3-03a、docs/06-test-plan.md 的 V1-32、V1-33、V1-34 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　让负责人看到可复算的发布风险和原因。
范围　backend/app/{api,schemas,domain,db,evaluation,worker}/、alembic/versions/、frontend/、tests/。范围外先说明并等待确认。
步骤　固定基线和政策 revision，复用调度和配对逻辑，在后台按完整计划集合计算；持久化报告、pairs 和证据。用组合 FK 防止错配目标。做政策创建、选择、禁用与报告页，按原修订展示阈值。区分源 Run 非终态 409 和同报告重放。
约束　不依赖 Judge 或校准表。需要复核的通过项保持 review_required。不可比不能被判成功，不开放 CI 写入或实际发布。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）；隔离测试库做 Alembic 空库及存量升级、ORM 差异检查；按前端锁文件运行类型检查、构建及本任务的 Playwright 实端用例。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　40 条中 36→38 因新增关键错误 failed，修复至 39 条正确可 passed。覆盖 39/40 时区分关键项缺证据与明确执行失败。关键标签无样本或无适用硬规则时证据不足。并发重放只得同一报告。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P3-03a 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P3-03b

### 独立复核和只读 CI 检查

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P3-03b 独立复核和只读 CI 检查，前置 P3-03a。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 v1.1 路线、上游合并和本项授权，缺少前提就报告并停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P3-03b、docs/06-test-plan.md 的 V1-32、V1-33、V1-34 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　让 CI 只接受待发变更对应的有效放行决定。
范围　backend/app/{api,schemas,domain,db,core}/、alembic/versions/、frontend/、scripts/、.github/workflows/、tests/。范围外先说明并等待确认。
步骤　实现独立 admin 复核、审计和短期 reports:read 令牌。候选前预登记变更、空间、基线和政策。正式身份核验候选配置、两侧 Run/Target 和 Manifest 摘要后锁定报告 ID。CI 按变更查受保护清单，仅核验对应空间的报告和政策。前端分列机器结论、有效决定和理由。
约束　禁止从 PR 内容任取报告、使用开发 Bearer、改写机器结果、导出密钥、自动合并或部署。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）；隔离测试库做 Alembic 空库及存量升级、ORM 差异检查；按前端锁文件运行类型检查、构建及本任务的 Playwright 实端用例；在 CI 隔离环境跑 V1-34 退出码矩阵。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　拒绝自审。拒批、超时、变更或摘要错绑、报告替换、撤权、缺字段和无证据均阻断。只读令牌不能读 Manifest。受控映射匹配且 ready + passed + allowed 才返回成功，提供退出码。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P3-03b 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P3-04

### 失败转回归与修复验证

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P3-04 失败转回归与修复验证，前置 P3-03b。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 v1.1 路线、上游合并和本项授权，缺少前提就报告并停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P3-04、docs/06-test-plan.md 的 V1-33、V1-34 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　让 QA 将一个关键失败变成后续每次发布都能重跑的用例。
范围　backend/app/{api,schemas,domain,db,evaluation,worker}/、alembic/versions/、frontend/、tests/。范围外先说明并等待确认。
步骤　在新草稿导入原 40 条，从失败侧栏将 gate-001 脱敏为带 critical 的边界变体 gate-041，预览并确认正确期望。来源与新增项原子写入，审核后另行发布。用基线和修复版在新版本分别新建 Run，重新生成报告、独立复核并更新测试绑定。
约束　不直接改已发布样本或自动外发，未确认的载荷不入库，演练报告不能用作生产放行。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）；隔离测试库做 Alembic 空库及存量升级、ORM 差异检查；按前端锁文件运行类型检查、构建及本任务的 Playwright 实端用例。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　同源同稿幂等、异体冲突、跨空间拒绝。旧报告不变、版本不可混比。41 条双侧重跑得 37/41 与 40/41，新报告不继承审批。留存阻断、修复、重审与 CI 结果。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P3-04 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P1-05

### 成员、模型与数据集管理页

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P1-05 成员、模型与数据集管理页，前置 P3-04。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 v1.1 路线、上游合并和本项授权，缺少前提就报告并停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P1-05、docs/06-test-plan.md 的 V1-11、V1-13 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　补齐首轮延后的管理操作。
范围　backend/app/{api,schemas,domain,db}/、frontend/、tests/。范围外先说明并等待确认。
步骤　增加授权样本分页 GET 与版本浏览，接已有归档、成员角色维护、Fake 和真实配置引用、禁用与空态。
约束　不开放注册或密钥输入，不复制后端身份校验逻辑。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）；按前端锁文件运行类型检查、构建及本任务的 Playwright 实端用例。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　验证最后管理员保护、撤权、跨空间游标、历史版本、归档后不可再运行、无权用户不可查看原文。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P1-05 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P2-08

### Advanced、概览与实时进度

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P2-08 Advanced、概览与实时进度，前置 P3-04。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 v1.1 路线、上游合并和本项授权，缺少前提就报告并停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P2-08、docs/06-test-plan.md 的 V1-23、V1-24 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　让多目标运行和历史概览复用已有 Run 契约。
范围　backend/app/{api,schemas,domain,db,evaluation,worker}/、alembic/versions/、frontend/、tests/、Caddyfile。范围外先说明并等待确认。
步骤　引入多目标、重复、统计选项和按 case_key 聚类的 bootstrap 复算和同 Run 对比。增加 overview_daily、可降级缓存、SSE 快照、重连补读、Advanced 和按需图表。
约束　不得用缓存授权，不因 SSE 失败丢失终态，不提前宣称达到性能预算。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）；隔离测试库做 Alembic 空库及存量升级、ORM 差异检查；按前端锁文件运行类型检查、构建及本任务的 Playwright 实端用例。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　实端验证 1,000 项上限、计数和预算、重复分组、投影新鲜度、SSE 撤权及降级，Quick 不回退。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P2-08 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P3-01

### 版本化 Rubric 与 Judge 执行

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P3-01 版本化 Rubric 与 Judge 执行，前置 P2-08。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 v1.1 路线、上游合并和本项授权，缺少前提就报告并停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P3-01、docs/06-test-plan.md 的 V1-31 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　让评分证据覆盖需要语义判断的维度。
范围　backend/app/{api,schemas,domain,db,adapters,evaluation,worker}/、alembic/versions/、frontend/、tests/。范围外先说明并等待确认。
步骤　扩展 Profile 和评分展示，同一 Worker 顺序执行候选与 Judge，分别限流和计量。校验 Rubric、结构、证据归属和权重，复用已持久化候选。
约束　不信任候选文本，不开启工具，不让未校准 Judge 支持放行。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）；隔离测试库做 Alembic 空库及存量升级、ORM 差异检查；按前端锁文件运行类型检查、构建及本任务的 Playwright 实端用例。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　用 stub 验证注入、伪引用、缺维度、格式修复预算、工件复用和 0/null。老规则结果不变。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P3-01 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P3-02

### Judge 校准与门禁复验

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P3-02 Judge 校准与门禁复验，前置 P3-01。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 v1.1 路线、上游合并和本项授权，缺少前提就报告并停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P3-02、docs/06-test-plan.md 的 V1-31、V1-32、V1-33 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　让发布人判断特定 Judge 是否有可信依据。
范围　backend/app/{api,schemas,domain,db,evaluation,worker}/、alembic/versions/、frontend/、tests/。范围外先说明并等待确认。
步骤　实现独立盲标、裁决、冻结 tune/holdout、只重判候选的校准 Run、Trust Center 和版本化 Judge 政策。修订绑定指定 judge_calibration_id，禁止自动改用最新校准。
约束　不能混用两组样本、泄露其他标注者答案或自动把校准 Run 算入常规指标。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）；隔离测试库做 Alembic 空库及存量升级、ORM 差异检查；按前端锁文件运行类型检查、构建及本任务的 Playwright 实端用例。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　重算 holdout 计数、混淆与同意率。无校准、版本不匹配或不可信一律阻断，规则旧报告不变。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P3-02 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P4-01

### Agent 契约和业务终态

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P4-01 Agent 契约和业务终态，前置 P1-05、P3-02。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 v1.1 路线、上游合并和本项授权，缺少前提就报告并停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P4-01、docs/06-test-plan.md 的 V1-41 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　用可复核的业务状态判断任务完成。
范围　backend/app/{agents,api,schemas,domain,db,adapters,evaluation,worker}/、alembic/versions/、pyproject.toml、uv.lock、tests/。范围外先说明并等待确认。
步骤　接入注册 LangGraph 图和只读工具，冻结契约、夹具与版本。先断言业务状态，再核验必要步骤、禁用调用、参数与最大步数。
约束　不接真实写工具、任意脚本或未经评审的可写模拟环境。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）；隔离测试库做 Alembic 空库及存量升级、ORM 差异检查。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　覆盖合规替代路径、违规顺序、错参、重复、超时以及声称成功但缺证据。评分在图外可独立重算。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P4-01 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P4-02

### Agent Trace 与失败定位

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P4-02 Agent Trace 与失败定位，前置 P4-01。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 v1.1 路线、上游合并和本项授权，缺少前提就报告并停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P4-02、docs/06-test-plan.md 的 V1-42 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　让有权用户从失败项查到终态断言及首个工具差异。
范围　backend/app/{api,schemas,domain,db,evaluation,worker}/、alembic/versions/、frontend/、tests/。范围外先说明并等待确认。
步骤　按 Attempt 和 ordinal 保存脱敏工具证据，提供契约选择、轨迹分页与时间线，保留重试历史。
约束　不得重放实际业务操作或显示秘密，不把其他尝试拼成成功轨迹。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）；隔离测试库做 Alembic 空库及存量升级、ORM 差异检查；按前端锁文件运行类型检查、构建及本任务的 Playwright 实端用例。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　浏览器核验首个差异、证据缺失、超时、非有效尝试、无权限和侧栏返回位置。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P4-02 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P4-03

### Agent 回归指标与门禁

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P4-03 Agent 回归指标与门禁，前置 P4-02。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 v1.1 路线、上游合并和本项授权，缺少前提就报告并停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P4-03、docs/06-test-plan.md 的 V1-41、V1-42 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　将 Agent 终态和关键违规纳入回归证据。
范围　backend/app/{api,schemas,domain,db,adapters,evaluation,worker}/、alembic/versions/、frontend/、tests/。范围外先说明并等待确认。
步骤　重算任务完成率、工具准确率和必需调用召回。按契约版本核验可比性，在报告展示分母与首差。
约束　不以文字承诺替代终态，不将工具数量直接视为质量。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）；隔离测试库做 Alembic 空库及存量升级、ORM 差异检查；按前端锁文件运行类型检查、构建及本任务的 Playwright 实端用例。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　验证重复调用不重复匹配、零分母为 null、禁止工具阻断、旧快照可查及异版不可比。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P4-03 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P5-01

### 预发 HTTPS、监控和告警

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P5-01 预发 HTTPS、监控和告警，前置 P4-03。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 v1.1 路线、上游合并和本项授权，缺少前提就报告并停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P5-01、docs/06-test-plan.md 的 V1-51 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　交付受保护的预发环境。
范围　scripts/、tests/、docs/08-deployment.md、docs/09-development-progress.md、Dockerfile、docker-compose.yml、Caddyfile、.github/workflows/。范围外先说明并等待确认。
步骤　取得域名和环境授权后部署审查镜像，检查 Caddy、TLS、可信代理、探针、SSE、队列、费用告警和最小访问。
约束　未授权不得切换正式域名、暴露 DB/Redis 或发起付费调用。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）；按前端锁文件运行类型检查、构建及本任务的 Playwright 实端用例；docker compose config --quiet 及隔离栈联调。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　在预发演练一次授权流程、模拟告警并留存脱敏响应和版本。真实调用无批准时单列待验。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P5-01 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P5-02

### 隔离恢复和安全演练

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P5-02 隔离恢复和安全演练，前置 P5-01。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 v1.1 路线、上游合并和本项授权，缺少前提就报告并停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P5-02、docs/06-test-plan.md 的 V1-51 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　证明回滚后仍能核对评测与发布依据。
范围　scripts/、tests/、docs/08-deployment.md、docs/09-development-progress.md。范围外先说明并等待确认。
步骤　在独立环境验证备份恢复、凭据轮换、干净 broker 下恢复非终态任务，逐项比对 Manifest、报告、审计和调用预留。
约束　未核实隔离目标不得恢复，不借用生产库做破坏性演练，不自动重放外部调用。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）；按前端锁文件运行类型检查、构建及本任务的 Playwright 实端用例；docker compose config --quiet 及隔离栈联调。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　记录实测 RPO/RTO、权限核对、丢失或重复项、恢复失败处理及手册。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P5-02 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```

## P5-03

### 性能基准与上线审查

```text
仓库 xiaoyuer128/llm-agent-evaluation-platform。只执行 P5-03 性能基准与上线审查，前置 P5-02。
检查 git status、分支、远端基线和前置证据，保留已有修改。先确认 v1.1 路线、上游合并和本项授权，缺少前提就报告并停在本项。
阅读 AGENTS.md、docs/10-implementation-tasks.md 的 P5-03、docs/06-test-plan.md 的 V1-52 和 docs/ 下编号 01、02、03、04、05、07、08、12 的对应章节，对照实现。
目标　提供可复现的性能数据与上线检查表。
范围　scripts/、tests/、docs/08-deployment.md、docs/09-development-progress.md、docs/06-test-plan.md。范围外先说明并等待确认。
步骤　按 06 构造 10 万项，分组测 Web Vitals、API、SSE 与 Worker。区分 Fake、stub 和获批真实调用，留存基准与瓶颈。
约束　不拿服务商耗时冒充 API 响应，不在本任务自动上线。保留 Workspace 隔离、角色和审计，日志与证据脱敏。外发和费用须单独批准。
验证　uv run --locked ruff check . 和 uv run --locked pytest -m "not live"（独立 PostgreSQL 17 的 TEST_DATABASE_URL）；按前端锁文件运行类型检查、构建及本任务的 Playwright 实端用例；docker compose config --quiet 及隔离栈联调。补齐成功、失败和越权用例，适用检查失败先定位，不降低断言。
通过条件　对照 4 vCPU、8 GB 预算报告各轮分位数、吞吐、错误、证据链接和剩余风险。未达要求阻断上线验收。
收尾　核对完整 diff、git diff --check 和密钥，按授权单独提交到审查分支，禁止强推或合并。汇报 P5-03 状态、前置、文件、命令、通过/失败/跳过、未验项、证据、风险和 Git 状态。停在本项。
```
