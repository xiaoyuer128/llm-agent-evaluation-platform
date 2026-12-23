import { createHash } from 'node:crypto'
import { createRequire } from 'node:module'
import { join } from 'node:path'

const require = createRequire(new URL('../../frontend/package.json', import.meta.url))
const { test, expect } = require('@playwright/test')
const { E2E_PRIMARY: primary, E2E_SECONDARY: secondary, E2E_PASSWORD: password } = process.env
const origin = 'http://127.0.0.1:5174'
const api = '/api/v1'
const button = (page, name) => page.getByRole('button', { name, exact: true })
const field = (page, name) => page.getByLabel(name, { exact: true })

async function snapshot(page, name) {
  const dir = process.env.E2E_SCREENSHOT_DIR
  if (dir) await page.screenshot({ path: join(dir, name + '.png'), fullPage: true, animations: 'disabled' })
}

async function login(page, user, path = '/') {
  await page.goto(path)
  await expect(field(page, '账号')).toBeVisible()
  if (user === 'operator') await snapshot(page, 'login')
  await field(page, '账号').fill(user)
  await field(page, '密码').fill(password)
  await button(page, '登录').click()
  await expect(button(page, '退出登录')).toBeEnabled()
  if (user !== 'empty') {
    await field(page, '工作空间').selectOption(primary)
    await expect(button(page, '主空间工单')).toBeEnabled()
  }
}

async function writeHeaders(request) {
  const { cookies } = await request.storageState()
  const csrf = cookies.find(cookie => cookie.name === 'eval_csrf').value
  return { Origin: origin, 'X-Workspace-ID': primary, 'X-CSRF-Token': csrf }
}

async function createDialog(page, name) {
  await button(page, '新建数据集').click()
  await field(page, '数据集名称').fill(name)
  await field(page, '描述').fill('售后工单分类验证')
  await button(page, '创建').click()
}

async function selectFile(page, rows) {
  await field(page, '选择 JSONL 文件').setInputFiles({
    name: 'tickets.jsonl',
    mimeType: 'application/x-ndjson',
    buffer: Buffer.from(rows.map(row => JSON.stringify(row)).join('\n') + '\n'),
  })
}

test('登录、逐行预检、同名文件替换、发布与深链恢复、登出', async ({ page }) => {
  await login(page, 'operator')
  await createDialog(page, '工单分类回归')
  await expect(page.getByRole('heading', { name: '工单分类回归' })).toBeVisible()
  await expect(page.getByText('尚无版本')).toBeVisible()
  await button(page, '新建版本').click()
  await expect(button(page, '发布版本')).toBeDisabled()

  const rows = [
    { case_key: 'refund', expectation: { accepted_answers: ['退款'] }, input: { question: '能退钱吗？' }, tags: ['售后'] },
    { case_key: 'delivery', expectation: { accepted_answers: ['物流'] }, input: { question: '到哪里了？' }, tags: [] },
  ]
  await selectFile(page, [rows[0], rows[0]])
  await button(page, '预检文件').click()
  await expect(page.getByRole('alert')).toContainText('第 2 行 · case_key · 样本标识重复')
  await expect(page.getByRole('alert')).toContainText('请求 ID')
  await expect(button(page, '确认导入')).toHaveCount(0)
  await selectFile(page, [rows[0]])
  await button(page, '预检文件').click()
  await expect(page.getByText('预检通过 1 条，尚未写入')).toBeVisible()
  await selectFile(page, rows)
  await expect(button(page, '确认导入')).toHaveCount(0)
  const preview = page.waitForResponse(response => response.url().endsWith('items:import?dry_run=true'))
  await button(page, '预检文件').click()
  expect(await (await preview).json()).toMatchObject({ valid_count: 2, inserted_count: 0, item_count: 0 })
  const link = new URL(page.url())
  const versions = api + '/datasets/' + link.searchParams.get('dataset') + '/versions'
  const read = await page.request.get(versions, { headers: { 'X-Workspace-ID': primary } })
  expect((await read.json()).items).toMatchObject([
    { id: link.searchParams.get('version'), status: 'draft', item_count: 0 },
  ])

  await button(page, '确认导入').click()
  await expect(page.getByText('已导入 2 条样本')).toBeVisible()
  await button(page, '发布版本').click()
  await button(page, '确认发布').click()
  // Match canonical JSON with Unicode preserved and keys sorted, independently of the API.
  const canonical = rows.map(({ case_key, expectation, input, tags }, ordinal) =>
    ({ case_key, expectation, input, ordinal, tags }))
  const checksum = createHash('sha256').update(JSON.stringify(canonical)).digest('hex')
  await expect(page.getByText('版本 v1 已发布')).toBeVisible()
  await expect(page.getByText('共 2 条样本')).toBeVisible()
  await expect(page.getByText(checksum)).toBeVisible()
  await expect(field(page, '选择 JSONL 文件')).toHaveCount(0)
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await snapshot(page, 'published')
  await button(page, '新建版本').click()
  await expect(field(page, '选择 JSONL 文件')).toBeAttached()
  await page.goto(link.href)
  await page.reload()
  await expect(field(page, '工作空间')).toHaveValue(primary)
  await expect(page.getByText(checksum)).toBeVisible()
  await button(page, '退出登录').click()
  await expect(field(page, '账号')).toBeVisible()
  expect((await page.request.get(api + '/auth/session')).status()).toBe(401)
})

test('没有成员关系时不请求数据集', async ({ page }) => {
  const requests = []
  page.on('request', req => {
    if (req.url().includes(api + '/datasets')) requests.push(req.method())
  })
  await login(page, 'empty')
  await expect(page.getByText('暂无可用工作空间')).toBeVisible()
  await expect(button(page, '新建数据集')).toHaveCount(0)
  expect(requests).toEqual([])
  await snapshot(page, 'empty')
})

test('viewer 隐藏写操作，服务端独立拒绝写入', async ({ page }) => {
  await login(page, 'viewer')
  await expect(button(page, '新建数据集')).toHaveCount(0)
  await expect(button(page, '新建版本')).toHaveCount(0)
  await expect(field(page, '选择 JSONL 文件')).toHaveCount(0)
  const response = await page.request.post(api + '/datasets', {
    headers: await writeHeaders(page.request),
    data: { name: '只读越权', kind: 'llm' },
  })
  expect(response.status()).toBe(403)
  expect((await response.json()).error.code).toBe('FORBIDDEN')
  await snapshot(page, 'viewer')
})

test('丢失 CSRF Cookie 后不允许写入，页面提示安全错误', async ({ page }) => {
  await login(page, 'operator')
  await page.context().clearCookies({ name: 'eval_csrf' })
  const rejected = page.waitForResponse(res =>
    res.request().method() === 'POST' && res.url().endsWith('/datasets'))
  await createDialog(page, '安全校验工单')
  expect((await rejected).status()).toBe(403)
  await expect(page.getByRole('alert')).toContainText('CSRF_INVALID')
  const result = await page.request.get(api + '/datasets', { headers: { 'X-Workspace-ID': primary } })
  expect((await result.json()).items.map(item => item.name)).not.toContain('安全校验工单')
})

test('管理员撤权后刷新立即清除当前工作空间内容', async ({ page, request }) => {
  await login(page, 'revocable')
  const signedIn = await request.post(api + '/auth/login', {
    headers: { Origin: origin },
    data: { login_name: 'admin', password },
  })
  expect(signedIn.status()).toBe(200)
  const revoked = await request.delete(api + '/workspace-members/' + process.env.E2E_REVOCABLE, {
    headers: await writeHeaders(request),
  })
  expect(revoked.status()).toBe(204)
  await button(page, '刷新数据集').click()
  await expect(page.getByText('暂无可用工作空间')).toBeVisible()
  await expect(button(page, '主空间工单')).toHaveCount(0)
  await expect(button(page, '新建数据集')).toHaveCount(0)
})

test('切换空间时迟到的真实响应不能覆盖新空间，刷新保留选择', async ({ page }) => {
  await login(page, 'operator')
  const received = Promise.withResolvers()
  const release = Promise.withResolvers()
  const finished = Promise.withResolvers()
  // Delay the real API response. No generated data or stubbed backend.
  await page.route('**/api/v1/datasets?*', async route => {
    const response = await route.fetch()
    received.resolve(await response.json())
    await release.promise
    await route.fulfill({ response })
    finished.resolve()
  }, { times: 1 })
  await button(page, '刷新数据集').click()
  try {
    expect((await received.promise).items.map(item => item.name)).toContain('主空间工单')
    await field(page, '工作空间').selectOption(secondary)
    await expect(button(page, '对照工单')).toBeEnabled()
  } finally {
    release.resolve()
  }
  await finished.promise
  await expect(button(page, '对照工单')).toBeEnabled()
  await expect(button(page, '主空间工单')).toHaveCount(0)
  await expect(page).toHaveURL(new RegExp('workspace=' + secondary))
  await page.reload()
  await expect(field(page, '工作空间')).toHaveValue(secondary)
  await expect(button(page, '对照工单')).toBeEnabled()
})

test('预检后另一客户端抢先发布，确认导入冲突时显示真实发布版本并锁定', async ({ page }) => {
  await login(page, 'operator')
  await createDialog(page, '并发发布工单')
  await expect(page.getByRole('heading', { name: '并发发布工单' })).toBeVisible()
  await button(page, '新建版本').click()
  const row = {
    case_key: 'pending', input: { question: '货物在哪里？' },
    expectation: { accepted_answers: ['物流'] }, tags: [],
  }
  await selectFile(page, [row])
  await button(page, '预检文件').click()
  await expect(page.getByText('预检通过 1 条，尚未写入')).toBeVisible()
  const params = new URL(page.url()).searchParams
  const version = api + '/datasets/' + params.get('dataset') + '/versions/' + params.get('version')
  const headers = await writeHeaders(page.request)
  const imported = await page.request.post(version + '/items:import?dry_run=false', {
    headers: { ...headers, 'Content-Type': 'application/x-ndjson' },
    data: JSON.stringify({ ...row, case_key: 'published' }) + '\n',
  })
  expect(imported.status()).toBe(200)
  expect((await imported.json()).inserted_count).toBe(1)
  const published = await page.request.post(version + ':publish', { headers })
  expect(published.status()).toBe(200)
  const result = await published.json()
  expect(result).toMatchObject({ status: 'published', item_count: 1 })
  const conflict = page.waitForResponse(res => res.url().endsWith(version + '/items:import?dry_run=false'))
  await button(page, '确认导入').click()
  const response = await conflict
  expect(response.status()).toBe(409)
  expect((await response.json()).error.code).toBe('VERSION_IMMUTABLE')
  await expect(page.getByText('版本 v1 已发布')).toBeVisible()
  await expect(page.getByText(result.checksum)).toBeVisible()
  await expect(page.getByRole('alert')).toContainText('VERSION_IMMUTABLE')
  await expect(button(page, '确认导入')).toHaveCount(0)
  await expect(field(page, '选择 JSONL 文件')).toHaveCount(0)
})

test('另一标签页切换为 admin 后，旧 operator 弹窗不能借用新会话创建数据集', async ({ page }) => {
  await login(page, 'operator')
  const name = '跨会话误写工单'
  await button(page, '新建数据集').click()
  await field(page, '数据集名称').fill(name)
  const other = await page.context().newPage()
  await other.goto('/')
  await expect(button(other, '退出登录')).toBeEnabled()
  const switched = await other.request.post(api + '/auth/login', {
    headers: { Origin: origin },
    data: { login_name: 'admin', password },
  })
  expect(switched.status()).toBe(200)
  const current = await page.request.get(api + '/auth/session')
  expect((await current.json()).login_name).toBe('admin')
  const writes = []
  page.on('request', req => {
    if (req.method() === 'POST' && req.url().endsWith(api + '/datasets')) writes.push(req.method())
  })
  await button(page, '创建').click()
  await expect(field(page, '账号')).toBeVisible()
  await expect(page.getByRole('alert')).toContainText('登录身份已变更')
  expect(writes).toEqual([])
  const list = await other.request.get(api + '/datasets', { headers: { 'X-Workspace-ID': primary } })
  expect(list.status()).toBe(200)
  expect((await list.json()).items.map(item => item.name)).not.toContain(name)
})

test('窄屏下载样例、导入 10 条工单、重新登录后打开指定版本', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 })
  await login(page, 'admin')
  await createDialog(page, '十条售后工单')
  await expect(page.getByRole('heading', { name: '十条售后工单' })).toBeVisible()
  await button(page, '新建版本').click()
  const downloaded = page.waitForEvent('download')
  await page.getByRole('link', { name: '下载工单样例' }).click()
  const sample = await downloaded
  expect(sample.suggestedFilename()).toBe('tickets.jsonl')
  const file = field(page, '选择 JSONL 文件')
  await file.setInputFiles({ name: 'empty.jsonl', mimeType: 'application/x-ndjson', buffer: Buffer.alloc(0) })
  await expect(page.getByRole('alert')).toContainText('文件为空')
  await expect(button(page, '预检文件')).toBeDisabled()
  await file.setInputFiles(await sample.path())
  await button(page, '预检文件').click()
  await expect(page.getByText('预检通过 10 条，尚未写入')).toBeVisible()
  await snapshot(page, 'preview-mobile')
  await button(page, '确认导入').click()
  await expect(page.getByText('已导入 10 条样本')).toBeVisible()
  await button(page, '发布版本').click()
  await button(page, '确认发布').click()
  await expect(page.getByText('版本 v1 已发布')).toBeVisible()
  const link = page.url()
  await button(page, '新建版本').click()
  await expect(file).toBeAttached()
  await button(page, '退出登录').click()
  await expect(field(page, '账号')).toBeVisible()
  await login(page, 'viewer', link)
  await expect(page.getByText('版本 v1 已发布')).toBeVisible()
  await expect(page.getByText('共 10 条样本')).toBeVisible()
  await expect(page).toHaveURL(link)
  await expect(button(page, '新建版本')).toHaveCount(0)
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375)
  await snapshot(page, 'published-mobile')
})
