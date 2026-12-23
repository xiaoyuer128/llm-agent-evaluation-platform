export interface SessionView {
  user_id: string
  login_name: string
  expires_at: string
}

export interface Workspace {
  id: string
  slug: string
  name: string
  role: 'viewer' | 'operator' | 'admin'
}

export interface Page<T> {
  items: T[]
  next_cursor: string | null
}

export interface Dataset {
  id: string
  name: string
  description: string
  kind: 'llm' | 'agent'
  created_at: string
  archived_at: string | null
}

export interface Version {
  id: string
  dataset_id: string
  version_no: number
  status: 'draft' | 'published'
  item_count: number
  checksum: string | null
  published_at: string | null
}

export interface ImportSummary {
  version_id: string
  dry_run: boolean
  valid_count: number
  inserted_count: number
  item_count: number
}

export interface ImportIssue {
  line: number
  field: string
  reason: string
}

const messages: Record<string, string> = {
  INVALID_CREDENTIALS: '账号或密码错误，请重新输入。',
  SESSION_CHANGED: '登录身份已变更，请刷新页面确认当前账号。',
  AUTH_REQUIRED: '请重新登录。',
  INVALID_TOKEN: '登录已失效，请重新登录。',
  RATE_LIMITED: '登录尝试过多，请稍后重试。',
  CSRF_INVALID: '安全校验失败，请刷新页面后重试。',
  FORBIDDEN: '当前角色没有操作权限。',
  RESOURCE_NOT_FOUND: '资源不存在或已无权访问。',
  INVALID_CURSOR: '分页信息已失效，请刷新列表。',
  DATASET_NAME_CONFLICT: '数据集名称已存在，请更换名称。',
  DATASET_ARCHIVED: '数据集已归档，无法修改。',
  VERSION_IMMUTABLE: '已发布版本不可修改，请新建版本。',
  EMPTY_FILE: '文件为空，请选择至少包含一条样本的 JSONL 文件。',
  DATASET_VERSION_EMPTY: '请先导入样本，再发布版本。',
  DATASET_IMPORT_INVALID: '文件校验失败，请检查出错的行。',
  PAYLOAD_TOO_LARGE: '单次导入最多 1,000 行，文件不能超过 5 MiB。',
  UNSUPPORTED_MEDIA_TYPE: '文件或请求格式不支持。',
  VALIDATION_ERROR: '请检查输入内容是否符合要求。',
  SERVICE_NOT_READY: '服务暂不可用，请稍后重试。',
  NETWORK_ERROR: '连接中断，请检查网络并刷新确认操作结果。',
}

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly requestId: string
  readonly issues: ImportIssue[]

  constructor(status: number, code: string, requestId = '', issues: ImportIssue[] = [], retry = 0) {
    super(code === 'RATE_LIMITED' && retry > 0
      ? `登录尝试过多，请在 ${retry} 秒后重试。`
      : messages[code] ?? '请求处理失败，请稍后重试。')
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.requestId = requestId
    this.issues = issues
  }
}

interface RequestOptions {
  method?: 'GET' | 'POST'
  body?: object | File
  workspace?: string
  signal?: AbortSignal
}

// Session cookies are shared by tabs. Never borrow another tab's new CSRF
// token to write from a screen that still displays the previous identity.
function currentCsrf() {
  return document.cookie.match(/(?:^|;\s*)eval_csrf=([^;]+)/)?.[1]
}

let sessionCsrf: string | undefined
export function forgetSession() {
  sessionCsrf = undefined
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', workspace, signal, body } = options
  const headers = new Headers({ Accept: 'application/json' })
  if (workspace) headers.set('X-Workspace-ID', workspace)
  const signingIn = path === '/auth/login'
  const csrf = currentCsrf()
  if (!signingIn && csrf && csrf !== sessionCsrf && (sessionCsrf || path !== '/auth/session')) {
    throw new ApiError(401, 'SESSION_CHANGED')
  }
  if (method === 'POST' && !signingIn && csrf) headers.set('X-CSRF-Token', csrf)
  if (body) headers.set('Content-Type', body instanceof File ? 'application/x-ndjson' : 'application/json')

  let response: Response
  try {
    response = await fetch('/api/v1' + path, {
      method,
      headers,
      body: body instanceof File ? body : JSON.stringify(body),
      signal,
      credentials: 'same-origin',
      redirect: 'error',
      cache: 'no-store',
    })
  } catch (cause) {
    if (signal?.aborted) throw cause
    throw new ApiError(0, 'NETWORK_ERROR')
  }

  if (response.status === 204) return undefined as T
  const data = await response.json().catch(() => null)
  signal?.throwIfAborted()
  if (!response.ok || data == null) {
    const problem = data?.error
    // Only the import endpoint returns line-level errors. Validation errors use loc/type.
    const issues = problem?.code === 'DATASET_IMPORT_INVALID' && Array.isArray(problem.details)
      ? problem.details : []
    throw new ApiError(
      response.status,
      problem?.code ?? 'HTTP_ERROR',
      response.headers.get('X-Request-ID') ?? problem?.request_id ?? '',
      issues,
      Number(response.headers.get('Retry-After')),
    )
  }
  if (!signingIn && currentCsrf() !== csrf) throw new ApiError(401, 'SESSION_CHANGED')
  if (signingIn || path === '/auth/session') sessionCsrf = currentCsrf()
  return data as T
}
