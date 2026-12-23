<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { ArrowDown, SwitchButton } from '@element-plus/icons-vue'
import { useSession } from './session'
import LoginPanel from './LoginPanel.vue'
import Workbench from './Workbench.vue'

const session = useSession()
const starting = ref(true)
const roles = { admin: '管理员', operator: '操作员', viewer: '只读' }

onMounted(async () => {
  await session.restore()
  starting.value = false
})

watch(() => session.user, (user) => {
  document.title = (user ? '数据集' : '登录') + ' · LLM Agent Evaluation Platform'
}, { immediate: true })

function changeWorkspace(event: Event) {
  session.select((event.target as HTMLSelectElement).value)
}
</script>

<template>
  <div v-if="starting" class="screen-state" role="status">正在恢复会话…</div>
  <LoginPanel v-else-if="!session.user" />
  <template v-else>
    <header class="topbar">
      <div class="topbar-inner">
        <div class="brand">
          <img src="/mark.svg" alt="" width="34" height="34">
          <span>LLM Agent <span class="brand-suffix">Evaluation Platform</span></span>
        </div>
        <div class="workspace-choice">
          <select aria-label="工作空间" :value="session.active?.id || ''"
            :disabled="session.busy || !session.workspaces.length" @change="changeWorkspace">
            <option value="" disabled>选择工作空间</option>
            <option v-for="space in session.workspaces" :key="space.id" :value="space.id">
              {{ space.name }}
            </option>
          </select>
          <ArrowDown aria-hidden="true" />
        </div>
        <div class="identity">
          <span class="avatar">{{ session.user.login_name.slice(0,1).toUpperCase() }}</span>
          <span class="login-name">{{ session.user.login_name }}</span>
          <span v-if="session.active" class="role">{{ roles[session.active.role] }}</span>
        </div>
        <button class="icon-button" title="退出登录" aria-label="退出登录" :disabled="session.busy"
          @click="session.logout()"><SwitchButton /></button>
      </div>
    </header>
    <main class="container">
      <p v-if="session.error" class="notice error" role="alert">{{ session.error }}</p>
      <Workbench v-if="session.active" :key="session.epoch" :workspace="session.active" />
      <section v-else class="panel empty">
        <h1>{{ session.workspaces.length ? '请选择工作空间' : '暂无可用工作空间' }}</h1>
        <p>{{ session.workspaces.length ? '在顶栏切换到有访问权限的工作空间。' : '请联系管理员添加成员权限，然后刷新。' }}</p>
        <button :disabled="session.busy" @click="session.refresh()">刷新工作空间</button>
      </section>
    </main>
  </template>
</template>
