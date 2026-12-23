<script setup lang="ts">
import { computed, onMounted, onBeforeUnmount, ref, shallowRef } from 'vue'
import { ElDialog } from 'element-plus'
import { Collection, FolderOpened, Plus, Refresh, Document } from '@element-plus/icons-vue'
import { ApiError, request, type Dataset, type Version, type Workspace, type Page } from './api'
import { useSession } from './session'
import VersionPanel from './VersionPanel.vue'
import Problem from './Problem.vue'

const props = defineProps<{workspace: Workspace}>()
const session = useSession()
const writable = computed(() => props.workspace.role !== 'viewer')
const datasets = ref<Dataset[]>([])
const versions = ref<Version[]>([])
const active = ref<Dataset>()
const version = ref<Version>()
const moreSets = ref<string|null>(null)
const moreVersions = ref<string|null>(null)
const loading = ref(false)
const saving = ref(false)
const busy = computed(() => loading.value || saving.value)
const error = shallowRef<ApiError>()
const creating = ref(false)
const name = ref('')
const description = ref('')
const hint = ref('')
const scope = new AbortController()
const { signal } = scope
onBeforeUnmount(() => scope.abort())

// Links select only data inside the already authorized workspace.
function remember() {
  const params = new URLSearchParams()
  params.set('workspace', props.workspace.id)
  if (active.value) params.set('dataset', active.value.id)
  if (version.value) params.set('version', version.value.id)
  history.replaceState(null, '', '/datasets?' + params)
}

async function run(action: () => Promise<void>) {
  if (busy.value) return
  loading.value = true
  error.value = undefined
  hint.value = ''
  try {
    await action()
  } catch (e) {
    if (signal.aborted) return
    const problem = e instanceof ApiError ? e : new ApiError(0, 'NETWORK_ERROR')
    error.value = problem
    if (problem.code === 'DATASET_ARCHIVED') {
      loading.value = false
      await reloadConflict(problem)
    } else session.denied(problem)
  } finally {
    loading.value = false
  }
}

function post<T>(path: string, body?: object) {
  return request<T>(path, { method: 'POST', workspace: props.workspace.id, body, signal })
}

async function page<T extends {id: string}>(path: string, cursor: string|null, wanted?: string) {
  const items: T[] = []
  do {
    const query = new URLSearchParams({limit:'30'})
    if (cursor) query.set('cursor', cursor)
    const result = await request<Page<T>>(path + (path.includes('?') ? '&' : '?') + query, {
      workspace: props.workspace.id, signal,
    })
    signal.throwIfAborted()
    items.push(...result.items)
    cursor = result.next_cursor
  } while (wanted && cursor && !items.some(item => item.id === wanted))
  return {items, cursor}
}

async function choose(set: Dataset, wanted?: string) {
  active.value = set
  version.value = undefined
  versions.value = []
  moreVersions.value = null
  remember()
  const result = await page<Version>(`/datasets/${set.id}/versions`, null, wanted)
  versions.value = result.items
  moreVersions.value = result.cursor
  version.value = wanted ? result.items.find(item => item.id === wanted) : result.items[0]
  if (wanted && !version.value) hint.value = '找不到指定版本，请重新选择。'
  remember()
}

const setsPath = '/datasets?kind=llm&archived=false'
function reload() {
  const params = new URLSearchParams(location.search)
  const same = params.get('workspace') === props.workspace.id
  const wanted = same ? params.get('dataset') || undefined : undefined
  const wantedVersion = same ? params.get('version') || undefined : undefined
  return run(async () => {
    const result = await page<Dataset>(setsPath, null, wanted)
    datasets.value = result.items
    moreSets.value = result.cursor
    const set = wanted ? result.items.find(item => item.id === wanted) : result.items[0]
    if (set) await choose(set, wantedVersion)
    else {
      active.value = undefined
      version.value = undefined
      if (wanted) hint.value = '找不到指定数据集，请重新选择。'
      remember()
    }
  })
}
onMounted(reload)

function loadMoreSets() {
  return run(async () => {
    const result = await page<Dataset>(setsPath, moreSets.value)
    datasets.value.push(...result.items)
    moreSets.value = result.cursor
  })
}

function loadMoreVersions() {
  return run(async () => {
    const result = await page<Version>(`/datasets/${active.value!.id}/versions`, moreVersions.value)
    versions.value.push(...result.items)
    moreVersions.value = result.cursor
  })
}

function openCreate() {
  name.value = description.value = ''
  error.value = undefined
  creating.value = true
}

function createDataset() {
  if (!writable.value || !name.value.trim()) return
  return run(async () => {
    const result = await post<Dataset>('/datasets', {
      name: name.value.trim(), description: description.value.trim(), kind: 'llm',
    })
    signal.throwIfAborted()
    creating.value = false
    datasets.value.unshift(result)
    await choose(result)
  })
}

function newVersion() {
  if (!writable.value) return
  return run(async () => {
    const result = await post<Version>(`/datasets/${active.value!.id}/versions`)
    signal.throwIfAborted()
    versions.value.unshift(result)
    version.value = result
    remember()
  })
}

function changeVersion(event: Event) {
  const id = (event.target as HTMLSelectElement).value
  version.value = versions.value.find(item => item.id === id)
  error.value = undefined
  hint.value = ''
  remember()
}

async function reloadConflict(conflict: ApiError) {
  version.value = undefined
  versions.value = []
  await reload()
  if (!error.value) error.value = conflict
}

function updated(result: Version) {
  if (version.value?.id !== result.id) return
  Object.assign(version.value, result)
}
</script>

<template>
  <div class="section-heading">
    <div><h1>数据集</h1><p>管理 LLM 评测样本和不可变的发布版本</p></div>
    <div class="actions">
      <button aria-label="刷新数据集" title="刷新数据集" :disabled="busy" @click="reload"><Refresh/></button>
      <button v-if="writable" class="primary" :disabled="busy" @click="openCreate">
        <Plus aria-hidden="true"/>新建数据集
      </button>
    </div>
  </div>
  <Problem v-if="error && !creating" :error="error"/>
  <p v-if="hint" role="status" class="notice">{{ hint }}</p>
  <p v-if="loading" class="progress" role="status">正在同步…</p>
  <div v-if="loading && !datasets.length" class="layout" aria-hidden="true">
    <div class="panel skeleton"></div><div class="panel skeleton"></div>
  </div>
  <section v-else-if="!datasets.length" class="panel empty">
    <div class="empty-symbol"><Collection /></div>
    <h2>{{ error ? '未能载入数据集' : '还没有数据集' }}</h2>
    <p v-if="!loading && !error">{{ writable ? '新建数据集后，创建一个草稿版本并导入 JSONL 样本。' : '当前工作空间还没有可查看的 LLM 数据集。' }}</p>
    <a v-if="writable" href="/tickets.jsonl" download><Document/>下载工单样例</a>
  </section>
  <div v-else class="layout">
    <aside class="panel library" aria-label="数据集列表">
      <h2>全部数据集</h2>
      <button v-for="item in datasets" :key="item.id" :aria-pressed="active?.id === item.id"
        :disabled="busy" @click="run(() => choose(item))">
        <FolderOpened aria-hidden="true"/><span>{{ item.name }}</span>
      </button>
      <button v-if="moreSets" :disabled="busy" @click="loadMoreSets">加载更多数据集</button>
    </aside>
    <section v-if="active" class="panel detail">
      <div class="line">
        <div><h2>{{ active.name }}</h2><p v-if="active.description">{{ active.description }}</p></div>
        <button v-if="writable" :disabled="busy" @click="newVersion"><Plus aria-hidden="true"/>新建版本</button>
      </div>
      <div v-if="versions.length" class="version-choice">
        <label for="version">版本</label>
        <select id="version" :value="version?.id ?? ''" :disabled="busy" @change="changeVersion">
          <option disabled value="">选择版本</option>
          <option v-for="v in versions" :key="v.id" :value="v.id">
            v{{ v.version_no }} · {{ v.status === 'published' ? '已发布' : '草稿' }} · {{ v.item_count }} 条
          </option>
        </select>
        <button v-if="moreVersions" :disabled="busy" @click="loadMoreVersions">加载更早版本</button>
      </div>
      <VersionPanel v-if="version" :key="version.id" :version="version" :workspace="workspace"
        :loading="loading" @update="updated" @busy="saving = $event" @conflict="reloadConflict" />
      <div v-else-if="loading" class="skeleton" aria-hidden="true"></div>
      <div v-else-if="!busy && !versions.length && !error" class="empty">
        <div class="empty-symbol"><Document/></div>
        <h3>尚无版本</h3><p v-if="writable">点击「新建版本」，为这份数据集创建第一个草稿。</p>
      </div>
    </section>
  </div>
  <ElDialog v-model="creating" title="新建数据集" width="min(450px, 94vw)"
    :close-on-click-modal="false" :close-on-press-escape="!busy" :show-close="!busy" destroy-on-close>
    <form class="create-form" @submit.prevent="createDataset">
      <label for="dataset-name">数据集名称</label>
      <input id="dataset-name" v-model="name" maxlength="120" placeholder="例如，售后工单分类" required>
      <label for="dataset-notes">描述</label>
      <textarea id="dataset-notes" v-model="description" rows="3" maxlength="2000" placeholder="可选，说明样本来源或评测目标"></textarea>
      <Problem v-if="error" :error="error"/>
      <div class="actions">
        <button type="button" :disabled="busy" @click="creating = false; error = undefined">取消</button>
        <button class="primary" :disabled="busy || !name.trim()">创建</button>
      </div>
    </form>
  </ElDialog>
</template>
