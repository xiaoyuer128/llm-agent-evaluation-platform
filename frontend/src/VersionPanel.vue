<script setup lang="ts">
import { computed, onBeforeUnmount, ref, shallowRef } from 'vue'
import { ElDialog } from 'element-plus'
import { CircleCheckFilled, Download, UploadFilled } from '@element-plus/icons-vue'
import { ApiError, request, type ImportSummary, type Version, type Workspace } from './api'
import { useSession } from './session'
import Problem from './Problem.vue'

const props = defineProps<{ workspace: Workspace; version: Version; loading: boolean }>()
const emit = defineEmits<{ busy: [value: boolean]; update: [value: Version]; conflict: [error: ApiError] }>()
const session = useSession()
const scope = new AbortController()
onBeforeUnmount(() => scope.abort())
const file = shallowRef<File>()
const preview = ref<ImportSummary>()
const notice = ref('')
const problem = shallowRef<ApiError>()
const working = ref(false)
const blocked = computed(() => working.value || props.loading)
const confirm = ref(false)
const draft = computed(() => props.version.status === 'draft' && props.workspace.role !== 'viewer')
const path = `/datasets/${props.version.dataset_id}/versions/${props.version.id}`

function pick(next?: File) {
  if (blocked.value) return
  file.value = next
  preview.value = undefined
  notice.value = ''
  problem.value = undefined
  if (next && (!next.size || next.size > 5 * 1024 * 1024)) {
    file.value = undefined
    problem.value = next.size ? new ApiError(413, 'PAYLOAD_TOO_LARGE') : new ApiError(422, 'EMPTY_FILE')
  }
}

function change(event: Event) {
  const input = event.target as HTMLInputElement
  pick(input.files?.[0])
  input.value = ''
}

async function submit(operation: 'check' | 'import' | 'publish') {
  if (blocked.value || !draft.value) return
  const selected = file.value
  if (operation === 'publish') {
    if (!confirm.value || selected || !props.version.item_count) return
  } else if (!selected || (operation === 'import' && !preview.value)) return

  working.value = true
  emit('busy', true)
  problem.value = undefined
  notice.value = ''
  preview.value = undefined
  const options = { method: 'POST' as const, workspace: props.workspace.id, signal: scope.signal }
  try {
    if (operation === 'publish') {
      const published = await request<Version>(path + ':publish', options)
      if (!scope.signal.aborted) emit('update', published)
    } else {
      const check = operation === 'check'
      const summary = await request<ImportSummary>(path + '/items:import?dry_run=' + check, {
        ...options, body: selected,
      })
      if (scope.signal.aborted) return
      emit('update', { ...props.version, item_count: summary.item_count })
      if (check) preview.value = summary
      else {
        file.value = undefined
        notice.value = `已导入 ${summary.inserted_count} 条样本`
      }
    }
  } catch (e) {
    if (scope.signal.aborted) return
    problem.value = e instanceof ApiError ? e : new ApiError(0, 'NETWORK_ERROR')
    session.denied(problem.value)
  } finally {
    working.value = false
    confirm.value = false
    emit('busy', false)
    if (problem.value?.status === 409 && !scope.signal.aborted) emit('conflict', problem.value)
  }
}
</script>

<template>
  <div class="version">
    <div class="line stats">
      <span class="badge" :class="{ live: version.status === 'published' }">
        {{ version.status === 'published' ? '已发布' : '草稿' }}
      </span>
      <span>共 <strong>{{ version.item_count }}</strong> 条样本</span>
      <button v-if="draft" class="primary" :disabled="blocked || !version.item_count || !!file"
        @click="confirm = true">发布版本</button>
    </div>
    <div v-if="version.status === 'published'" class="published">
      <CircleCheckFilled aria-hidden="true"/>
      <div>
        <h3>版本 v{{ version.version_no }} 已发布</h3>
        <p v-if="version.published_at">{{ new Date(version.published_at).toLocaleString('zh-CN') }} · 该版本已锁定</p>
        <small>SHA-256 校验和</small>
        <code>{{ version.checksum }}</code>
      </div>
    </div>
    <template v-else-if="draft">
      <div class="line import-title">
        <h3>导入样本</h3>
        <a href="/tickets.jsonl" download><Download aria-hidden="true"/>下载工单样例</a>
      </div>
      <label class="drop" :class="{ disabled: blocked }" @dragover.prevent
        @drop.prevent="pick($event.dataTransfer?.files[0])">
        <input type="file" aria-label="选择 JSONL 文件" accept=".jsonl,.ndjson" :disabled="blocked" @change="change">
        <UploadFilled aria-hidden="true"/>
        <strong>{{ file ? file.name : '点击选择或拖入 JSONL 文件' }}</strong>
        <span>{{ file ? '点击更换文件，更换后需重新预检' : 'UTF-8 编码 · 每次最多 1,000 行，5 MiB' }}</span>
      </label>
      <div class="line import-actions">
        <span v-if="working" role="status">正在处理…</span>
        <span v-else-if="preview" class="positive" role="status">预检通过 {{ preview.valid_count }} 条，尚未写入</span>
        <span v-else-if="notice" class="positive" role="status">{{ notice }}</span>
        <span v-else>预检仅校验文件，确认后写入草稿。</span>
        <div class="actions">
          <button v-if="file" :disabled="blocked" @click="pick()">移除</button>
          <button v-if="preview" class="primary" :disabled="blocked" @click="submit('import')">确认导入</button>
          <button v-else :disabled="blocked || !file" @click="submit('check')">预检文件</button>
        </div>
      </div>
      <Problem v-if="problem" :error="problem"/>
    </template>
    <p v-else>你拥有只读权限，可以查看版本信息。</p>
  </div>
  <ElDialog v-model="confirm" title="发布版本" width="min(420px, 94vw)" destroy-on-close
    :close-on-click-modal="false" :close-on-press-escape="!working" :show-close="!working">
    <p>确认发布 v{{ version.version_no }} 的 {{ version.item_count }} 条样本？发布后无法修改此版本。</p>
    <template #footer>
      <div class="actions">
        <button :disabled="working" @click="confirm = false">取消</button>
        <button class="primary" :disabled="working" @click="submit('publish')">确认发布</button>
      </div>
    </template>
  </ElDialog>
</template>
