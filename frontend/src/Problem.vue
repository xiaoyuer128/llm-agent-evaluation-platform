<script setup lang="ts">
import type { ApiError } from './api'
defineProps<{ error: ApiError }>()
const reasons: Record<string, string> = {
  empty: '空行', invalid_utf8: '编码应为 UTF-8', invalid_json: 'JSON 格式错误',
  duplicate: '样本标识重复', missing: '缺少必填字段', extra_forbidden: '包含未知字段',
  string_too_short: '内容过短', value_error: '内容不符合规则',
}
</script>

<template>
  <div class="notice error" role="alert">
    <strong>{{ error.message }}</strong>
    <ul v-if="error.issues.length">
      <li v-for="item in error.issues" :key="item.line">
        第 {{ item.line }} 行 · {{ item.field }} · {{ reasons[item.reason] ?? item.reason }}
      </li>
    </ul>
    <small>{{ error.code }} <template v-if="error.requestId">· 请求 ID {{ error.requestId }}</template></small>
  </div>
</template>
