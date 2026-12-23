import { defineStore } from 'pinia'
import { ref } from 'vue'
import { ApiError, forgetSession, request, type Page, type SessionView, type Workspace } from './api'

async function memberships(signal: AbortSignal): Promise<Workspace[]> {
  const result: Workspace[] = []
  const query = new URLSearchParams({ limit: '200' })
  for (;;) {
    const page = await request<Page<Workspace>>(`/workspaces?${query}`, { signal })
    result.push(...page.items)
    if (!page.next_cursor) return result
    query.set('cursor', page.next_cursor)
  }
}

function describe(cause: unknown): string {
  if (!(cause instanceof ApiError)) return '无法读取会话，请刷新页面重试。'
  return cause.requestId ? `${cause.message}（请求 ID ${cause.requestId}）` : cause.message
}

export const useSession = defineStore('session', () => {
  const user = ref<SessionView | null>(null)
  const workspaces = ref<Workspace[]>([])
  const active = ref<Workspace | null>(null)
  const epoch = ref(0)
  const busy = ref(false)
  const error = ref('')
  let pending: AbortController | null = null

  // Only a hint for this tab. The current membership list always decides access.
  function preference(id: string, value?: string | null): string | null {
    const key = `workspace:${id}`
    try {
      if (value === undefined) return sessionStorage.getItem(key)
      if (value === null) sessionStorage.removeItem(key)
      else sessionStorage.setItem(key, value)
    } catch {
      // Browsers with storage disabled can still use the in-memory selection.
    }
    return null
  }

  function activate(space: Workspace | null) {
    if (active.value?.id !== space?.id || active.value?.role !== space?.role) epoch.value++
    active.value = space
    if (user.value && space) preference(user.value.user_id, space.id)
  }

  function select(id: string) {
    const space = workspaces.value.find(item => item.id === id)
    if (!space || busy.value) return
    error.value = ''
    activate(space)
  }

  function clear(keepLink = false) {
    pending?.abort()
    forgetSession()
    if (!keepLink) history.replaceState(null, '', '/')
    pending = null
    busy.value = false
    if (user.value) preference(user.value.user_id, null)
    user.value = null
    workspaces.value = []
    active.value = null
    epoch.value++
  }

  async function load(mode: 'restore' | 'login' | 'refresh' | 'logout', credentials?: {
    login_name: string
    password: string
  }) {
    if (busy.value) return
    busy.value = true
    error.value = ''
    pending = new AbortController()
    const { signal } = pending
    try {
      if (mode === 'logout') {
        await request<void>('/auth/logout', { method: 'POST', signal })
        clear()
        return
      }
      const identity = credentials
        ? await request<SessionView>('/auth/login', { method: 'POST', body: credentials, signal })
        : await request<SessionView>('/auth/session', { signal })

      if (user.value?.user_id !== identity.user_id) {
        workspaces.value = []
        active.value = null
        epoch.value++
      }
      user.value = identity
      const linked = new URLSearchParams(location.search).get('workspace')
      const previous = active.value?.id ?? linked ?? preference(identity.user_id)
      const spaces = await memberships(signal)
      if (signal.aborted) return
      workspaces.value = spaces
      const next = previous ? spaces.find(item => item.id === previous) : spaces[0]
      activate(next ?? null)
      if (previous && !next) {
        error.value = '当前工作空间的访问权限已变更，请重新选择工作空间。'
      }
    } catch (cause) {
      if (signal.aborted) return
      if (cause instanceof ApiError && cause.status === 401) {
        clear(mode === 'restore' || mode === 'login')
        if (mode === 'logout' && cause.code !== 'SESSION_CHANGED') return
        if (mode === 'restore' && cause.code === 'AUTH_REQUIRED') return
      } else if (mode !== 'logout') {
        workspaces.value = []
        activate(null)
      }
      error.value = describe(cause)
    } finally {
      if (!signal.aborted) {
        pending = null
        busy.value = false
      }
    }
  }

  function denied(cause: ApiError) {
    if (cause.status === 401) {
      clear()
      error.value = describe(cause)
    } else if (cause.status === 404 || cause.code === 'FORBIDDEN') {
      void load('refresh')
    }
  }

  return {
    user, workspaces, active, busy, error, epoch, select, denied,
    restore: () => load('restore'),
    refresh: () => load('refresh'),
    login: (name: string, password: string) => load('login', { login_name: name.trim(), password }),
    logout: () => load('logout'),
  }
})
