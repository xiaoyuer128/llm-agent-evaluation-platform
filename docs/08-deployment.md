# 08 部署与运维

**v1.0 自托管设计。** 当前 Compose 只声明 PostgreSQL 容器。完整应用和线上环境按阶段交付。

## 当前可运行范围

准备 Git、Python 3.12、uv 与 Docker Compose v2。`uv sync --locked` 后可运行 Ruff、单元和 API 测试。当前 Compose 采用 PostgreSQL 17，开发端口仅绑 `127.0.0.1:5432`，命名卷保存数据；卷重启持久化仍待 P1 验收。开发默认密码位置仅供本地占位。

1. 执行 `docker compose config --quiet`、`docker compose up -d --wait postgres`。
2. 将 `.env.example` 作为环境变量设置模板；当前 Settings 从进程环境读取，配置匹配的 `DATABASE_URL` 和 `CURSOR_SIGNING_KEY`；启用本地认证需同时提供 `DEV_AUTH_TOKEN`、`DEV_AUTH_ROLE` 和 `DEV_AUTH_SUBJECT_ID`。
3. 执行 `uv run --locked alembic upgrade head`、`uv run --locked alembic current`，确认 `0001_m1_core`，再运行 `uv run --locked uvicorn backend.app.main:app`。开发探针与 Swagger 可访问；正式身份流程待 P1。
4. PostgreSQL 集成测试只用名称以 `_test` 结尾且与开发库独立的 `TEST_DATABASE_URL`，运行 `uv run --locked pytest -m integration tests/integration`。

## 目标服务与启动

| 阶段 | Compose 服务 | 退出验证 |
| --- | --- | --- |
| P1 | postgres、migrate、api、caddy；Caddy 提供 Vue 静态包并同源代理 | 从空环境执行 migration one-shot，再首次登录并发布样本；隔离环境验证持久化、重启和升级 |
| P2 | 增加 redis、dispatcher、worker，启用真实适配器 | 停 Redis 后仍能受理，恢复后积压可收敛，出站仅 Worker |
| P3–P4 | 复用上述服务运行校准、报表和 Agent；禁止特权运行工具 | 独立限额、模型费用对账、Trace 脱敏和证据绑定 |
| P5 | 在已评审域名启用正式 HTTPS、监控及备份演练 | TLS、审计、备份恢复、滚动或停机发布回滚说明、V1-51/52 证据 |

目标只有 Caddy 暴露 80/443，数据库和 Redis 在私网。开发绑定 loopback。`/api/v1/*` 及探针代理给 FastAPI，其他可访问路径回落 Vue；为 SSE 禁用代理缓冲。按 postgres healthy → 迁移容器完成 → API/Worker → Caddy 检查，启动应用不自动迁移。API 通用处理期限初始 5 秒（流式导入、SSE 独立限时），代理错误使用可重试 503/504 语义，用户界面保留可用的 Request ID。P1 固定 Node LTS 与前端 lockfile 的具体版本，CI 再验证 uv、Ruff、pytest、构建、Compose 和 Playwright。生产用版本化不可变镜像，以 SHA 和 SBOM 记录候选版。

## 密钥与配置

- P1 初始 admin 和用户由受控主机 CLI 建立，密码经安全输入读取并用 Argon2id 入库；部署后及时禁用开发认证。P1 生产模式在账户服务或 schema 不可用时保持 fail closed。
- P2 `MODEL_CREDENTIAL_KEYS_FILE` 挂载 AES-256-GCM 独立 key ring，不在 Compose YAML、镜像和应用日志嵌入密钥。受控 CLI 按 workspace 和管理员主体登记或轮换，生成新的不可变凭据 revision，Worker 依 `key_version` 解密。API/浏览器只收受控端点引用与凭据 ID，备份和密钥独立保存。先上线新 key 再重加密或产生新 revision，确认旧数据保留期与恢复验证后才撤旧 key。
- 模型端点配置由运维部署，禁止 URL 或秘密从表单进入。Run 限额、出站超时、Redis broker/cache 连接和会话配置分别注入。合成样本、凭据轮换和外发须经审批，预发无默认付费密钥。

## 发布、监控与恢复

- P5 配置结构化日志及监控，跟踪 API/SQL P95、SSE 延迟、池等待、Outbox 积压年龄、运行终态计数、Worker 重试/过期租约、费用未知/超额、Redis 可用与投影滞后。使用受控指标标签，按工作空间权限查询证据。外部探针和监控访问受保护。
- 迁移前备份且检查兼容，暂停需要的写入和 Dispatch，先迁移再启新版，验证 API/readiness、浏览器和真实候选小样本。代码可回滚时保留兼容 schema；不可逆迁移用隔离验证的备份恢复，将报告和证据逐项对账。
- PostgreSQL 做加密备份和可用时点恢复演练，备份覆盖业务数据、审计和 Manifest。暂定 RPO ≤24 h、RTO ≤4 h，均待 P5 确认和实测。恢复到隔离库并以干净 Redis broker 启动，从数据库重扫非终态执行项，并核对版本、行数、校验和、历史报告。正式域名、部署提供方、留存期及值班人见 [待审查决策](09-development-progress.md#待审查决策)。
