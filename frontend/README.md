# 数据集工作台 · P1-03

使用 Vue 3 和同源 Session 连接当前 FastAPI。开发机需要 Python 3.12、uv、PostgreSQL 17、Node.js 22.22.0 和 npm 10.2.3。使用 `.nvmrc` 和 `package-lock.json` 固定运行环境和依赖。

## 本地联调

1. 在仓库根目录执行 `uv sync --locked`。按[部署说明](../docs/08-deployment.md)为 API 进程设置本地数据库和签名密钥。使用[本地账号](../docs/09-development-progress.md#p1-02-本地运行)配置专用限流密钥，移除开发 Bearer 配置。
2. 将 API 进程的 `AUTH_ALLOWED_ORIGINS` 设为 `["http://127.0.0.1:5173"]`，匹配浏览器实际来源。确认开发数据库后执行 `uv run --locked alembic upgrade head`，在已有工作空间建立管理员或使用已有账号。
3. 在仓库根目录运行 `uv run --locked uvicorn backend.app.main:app --no-proxy-headers`。另开终端进入 `frontend/`，执行以下命令。

```sh
npm ci
npm run dev
```

打开 [本地工作台](http://127.0.0.1:5173)。Vite 只监听回环地址，将 `/api/v1` 转发到 `http://127.0.0.1:8000`。如端口不同，可在 Vite 进程设置 `API_TARGET` 指向本地 API。不要向前端环境写入数据库或模型凭据。

## 手动验收

以 operator 或 admin 登录，选工作空间，新建数据集和版本。在草稿里下载[工单样例](public/tickets.jsonl)，选择该文件并预检。此时应显示 10 条有效、草稿仍有 0 条。确认导入后核对 10 条样本，再发布并检查 SHA-256 校验和。复制版本链接给有权访问的 viewer，可查看版本信息和校验和。此流程不调用模型。

## 自动验收

在 `frontend/` 执行。`npm run build` 包含类型检查。首次运行 Playwright 前安装 Chromium。

```sh
npm run typecheck
npm run build
npx playwright install chromium
npm run e2e
```

`npm run e2e` 需要预先配置独立的 `TEST_DATABASE_URL`。指定本机 PostgreSQL 17 的 `127.0.0.1` 或 `[::1]`，数据库名以 `_test` 结尾，须与 `DATABASE_URL` 不同。连接串不要带查询参数或使用 `PGSERVICE`。测试账号需要在该测试库创建 schema 的权限。

测试自动迁移一个随机命名的 schema、生成临时账号并启动 FastAPI（8013）和 Vite（5174）。预留这两个回环端口。结束时清理该 schema。可选设置 `E2E_SCREENSHOT_DIR` 保存合成数据截图，不要提交测试输出。
