# 08 部署与运维

**v1.1 路线细化 · 待人工审查。** 当前 Compose 只声明 PostgreSQL。先在单机受控环境验收真实评测与回归报告，正式对外部署仍按 P5 单独验收。

## 当前可运行范围

准备 Git、Python 3.12、uv 与 Docker Compose v2。`uv sync --locked` 后可运行 Ruff、单元和 API 测试。当前 Compose 采用 PostgreSQL 17，开发端口仅绑 `127.0.0.1:5432`，命名卷保存数据；卷重启持久化仍待 P1 验收。开发默认密码位置仅供本地占位。

1. 按 `.env.example` 在进程环境设置 `APP_ENV=local`、指向本地开发库的 `DATABASE_URL` 和独立的 `CURSOR_SIGNING_KEY`，替换占位符。Settings 不自动读取本地文件。首次建库时 `POSTGRES_PASSWORD` 和 DSN 中的密码需匹配，已有卷沿用实际数据库凭据。
2. 执行 `docker compose config --quiet`、`docker compose up -d --wait postgres`。核对分支和目标库，已有数据先备份，再执行 `uv run --locked alembic upgrade head` 和 `uv run --locked alembic current`。期望版本见下表。历史库升级前核对迁移路径，避免旧程序连接新 schema。
3. 按下表配置认证后，用 `uv run --locked uvicorn backend.app.main:app --no-proxy-headers` 直接启动。检查 `/health/live`、`/health/ready` 和 `/docs`。本地探针成功只证明对应检查通过，浏览器登录和模型运行各自需要验收。
4. 集成测试只用名称以 `_test` 结尾且与开发库独立的 PostgreSQL 17 `TEST_DATABASE_URL`，运行 `uv run --locked pytest -m "integration and not live" tests/integration`。

| 本次核对版本 | Schema head | 认证方式 |
| --- | --- | --- |
| 历史快照 `5406379`，仅作升级起点 | `0002_p1_workspaces` | local/test 指定 `DEV_AUTH_TOKEN`、`DEV_AUTH_ROLE`、`DEV_AUTH_SUBJECT_ID` 与 `DEV_AUTH_WORKSPACE_ID`。带匹配的 `X-Workspace-ID` 访问数据集和 Fake 模型配置。 |
| 当前主线 `ba36e8a`，含 P1-02 | `0003_p1_authentication` | Web 使用 Session。设置 `AUTH_ALLOWED_ORIGINS` 为精确来源的 JSON 数组和至少 32 字符的专用 `AUTH_RATE_LIMIT_KEY`，仅使用会话时移除全部开发 Bearer 配置。按[账号初始化](09-development-progress.md#p1-02-本地运行)在已有空间建立首位管理员。 |

P1-02 的开发 Bearer 保留原资源路径，禁止与会话混用或操作账号及成员。后续真实模型验收要求正式会话与有效成员授权。

### 工作台分支验证

P1-03 的 [联调说明](https://github.com/xiaoyuer128/llm-agent-evaluation-platform/blob/03d824d72db5d11f2071208da1508368e4d8e80e/frontend/README.md) 仅适用于含该实现的工作树。Node.js 22.22.0、npm 10.2.3，在 `frontend/` 下按锁文件执行 `npm ci`、`npm run typecheck`、`npm run build`。本地联调的 Vite 来源为 `http://127.0.0.1:5173`，需加入 API 的精确 Origin 列表。

Playwright 准备 Chromium 后，在独立回环 PostgreSQL 17 测试库配置下执行 `npm run e2e`。该脚本启动临时 API 与 Vite，使用隔离 schema。P1-04 另从 Caddy 的地址访问构建产物，验证深链刷新、登录、CSRF、导入发布、卷重启和代理来源。两组结果分别记录。

## 目标服务与启动

| 阶段 | Compose 服务 | 退出验证 |
| --- | --- | --- |
| P1-04 | postgres、migrate、api、caddy；同源提供 P1-03 Vue 静态包与 API | 空环境执行一次迁移，登录并发布样本；验证持久化、升级、可信代理和无付费密钥的 CI。P2-01 配置后端可并行。 |
| P2-02b | 在 P1-04 应用栈增加 redis、dispatcher、worker | Fake 跑通调度，停 Redis 后仍能受理，恢复后积压收敛。按运行和样本核对唯一结果。 |
| P2-03 至 P2-06 | 在 Worker 镜像启用受控 HTTPX 适配器，API 与浏览器不直连模型 | 先验证 stub、预算与故障，再按批准范围验证小样本真实运行。P2-04/05 轮询结果，无 SSE 前置条件。 |
| P2-07、P3-03a/b、P3-04 | 复用同一应用栈进行比较、报告计算、复核及失败转回归 | 只读 CI 验证报告匹配、可放行、拒绝及证据不足场景；不授予部署或模型调用权限。 |
| P2-08、P3-01/02、P4 | 扩充 SSE 和 Overview、校准与 Agent，无特权工具 | 重连与投影对账，独立限额、Judge 可信校准、Trace 脱敏和夹具终态验证 |
| P5 | 在已评审域名启用正式 HTTPS、监控及备份演练 | TLS、审计、备份恢复、滚动或停机发布回滚说明、V1-51/52 证据 |

正式目标只有 Caddy 暴露 80/443，数据库和 Redis 在私网。开发绑定 loopback。`/api/v1/*` 及探针代理给 FastAPI，其他可访问页面回落 Vue；只信任来自指定代理的转发信息，按浏览器实际来源配置 Origin。P2-08 为 SSE 禁用代理缓冲。按 postgres healthy → 迁移容器完成 → API → Caddy 检查；P2-02b 起在迁移完成、Redis 健康后启动 Dispatcher 与 Worker，应用启动不自动迁移。API 通用处理期限初始 5 秒（流式导入、SSE 独立限时），代理错误使用可重试 503/504 语义，界面保留可用的 Request ID。P1 固定 Node LTS 与前端 lockfile，CI 验证 uv、Ruff、pytest、构建、Compose 和 Playwright。生产用不可变镜像，以 SHA 和 SBOM 记录候选版。

## 密钥与配置

- P1 初始 admin 和用户由受控主机 CLI 建立，密码经安全输入读取并用 Argon2id 入库；部署后及时禁用开发认证。P1 生产模式在账户服务或 schema 不可用时保持 fail closed。
- P2 `MODEL_CREDENTIAL_KEYS_FILE` 挂载 AES-256-GCM 独立 key ring，不在 Compose YAML、镜像和应用日志嵌入密钥。受控 CLI 按 workspace 和管理员主体登记或轮换，生成新的不可变凭据 revision，Worker 依 `key_version` 解密。API/浏览器只收受控端点引用与凭据 ID，备份和密钥独立保存。先上线新 key 再重加密或产生新 revision，确认旧数据保留期与恢复验证后才撤旧 key。
- 模型端点配置由运维部署，禁止 URL 或秘密从表单进入。Run 限额、出站超时、Redis broker/cache 连接和会话配置分别注入。合成样本、凭据轮换和外发须经审批，预发无默认付费密钥。

## 真实评测与发布验收步骤（待实施）

1. **离线预检。** 在隔离空间验证迁移、成员权限、受控端点与价格版本。普通 CI 排除 `live`，Fake 验证调度，HTTPX stub 验证超时、重试、费用未知与预算不足。没有出站批准、价格上界、有效预算或安全凭据时停在这里，记录真实验收未执行。
2. **P2-06 人工批准后运行。** 记录批准的供应商、端点、模型、地区、数据范围、Token、币种与金额、调用次数上限。在已配置空间发布 10 条合成售后工单，选择单个真实模型、一次重复和 `exact_match`。检查估算、Token、币种、费用和最大调用次数，确认后启动。轮询到终态，核对 10 个执行项、尝试、评分证据和 Manifest。遇到未知计费保留预留，先对账再决定是否重跑。
3. **P2-07 验证变更。** 用可控夹具验证差异。若另有第二次真实调用授权，固定数据版本与评分口径，只改变模型或 Prompt，再次估算并确认后运行。保存两次 Run 和目标 ID、代码版本、Manifest 摘要、配对覆盖、硬规则变化、按币种的已知费用和未知数量。授权证据中分别记录排队、供应商和评分耗时，禁止把凭据和原始载荷写入 CI 日志。
4. **P3-03a/b 检查发布判定。** 发布负责人先登记变更、基线和政策，再按[复核流程](07-evaluation-design.md#p3-03b-独立复核和-ci)核验候选、目标对及 Manifest 摘要，绑定报告 ID。发布流水线从受控清单读取预期工作空间、报告 ID 和政策 ID，用该空间的 `reports:read` 令牌读取指定报告。仅在标识匹配、`status=ready`、`verdict=passed` 且 `effective_decision=allowed` 时通过。超时、身份失效、证据不足、复核未完成或响应不匹配均阻断。该步骤不自动发布平台或被测应用。

## 发布、监控与恢复

- P5 配置结构化日志及监控，跟踪 API/SQL P95、SSE 延迟、池等待、Outbox 积压年龄、运行终态计数、Worker 重试/过期租约、费用未知/超额、Redis 可用与投影滞后。使用受控指标标签，按工作空间权限查询证据。外部探针和监控访问受保护。
- 迁移前备份且检查兼容，暂停需要的写入和 Dispatch，先迁移再启新版，验证 API/readiness、浏览器和真实候选小样本。代码可回滚时保留兼容 schema；不可逆迁移用隔离验证的备份恢复，将报告和证据逐项对账。
- PostgreSQL 做加密备份和可用时点恢复演练，备份覆盖业务数据、审计和 Manifest。暂定 RPO ≤24 h、RTO ≤4 h，均待 P5 确认和实测。恢复到隔离库并以干净 Redis broker 启动，从数据库重扫非终态执行项，并核对版本、行数、校验和、历史报告。正式域名、部署提供方、留存期及值班人见 [待审查决策](09-development-progress.md#待审查决策)。
