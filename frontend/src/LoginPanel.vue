<script setup lang="ts">
import { ref } from 'vue'
import { ArrowRight, Hide, Lock, User, View } from '@element-plus/icons-vue'
import { useSession } from './session'

const session = useSession()
const name = ref('')
const password = ref('')
const visible = ref(false)
async function signIn() {
  if (session.busy || !name.value.trim() || !password.value) return
  await session.login(name.value.trim(), password.value)
  password.value = ''
  visible.value = false
}

// Sample the same curved surface along each axis to draw the wire mesh.
function point(i: number, j: number) {
  const u = i / 80, v = j / 40
  const x = 860 * u - 130 + 110 * v
  const y = 194 + 164 * v - 120 * u
    + 77 * Math.sin(u * 7.8 + v * 2.3) + 32 * Math.cos(u * 10 - v * 3)
  return x.toFixed(1) + ',' + y.toFixed(1)
}
const curves = Array.from({ length: 41 }, (_, j) =>
  Array.from({ length: 81 }, (_, i) => point(i, j)).join(' '))
const ribs = Array.from({ length: 81 }, (_, i) =>
  Array.from({ length: 41 }, (_, j) => point(i, j)).join(' '))
</script>

<template>
  <main class="sign-in">
    <section class="cover">
      <div class="brand">
        <img src="/mark.svg" alt="" width="36" height="36">
        LLM Agent Evaluation Platform
      </div>
      <div class="cover-title">
        <h1>AI 评测工作台</h1>
        <p>管理评测数据，追溯每一次版本变更。</p>
      </div>
      <svg viewBox="0 0 680 480" preserveAspectRatio="none" class="mesh" aria-hidden="true">
        <defs>
          <linearGradient id="stroke" x2="0.8" y2="0.6">
            <stop stop-color="#408c84"/><stop offset=".5" stop-color="#9bffdf"/>
            <stop offset="1" stop-color="#50be96"/>
          </linearGradient>
        </defs>
        <g stroke="url(#stroke)" stroke-width=".95" fill="none">
          <polyline v-for="(p, i) in curves" :key="i" :points="p" :opacity="0.85 - i / 80"/>
          <polyline v-for="(p, i) in ribs" :key="'r'+i" :points="p" opacity=".28"/>
        </g>
        <g v-for="([i,j], index) in [[24, 9], [47, 17], [59, 34]]" :key="index"
           :transform="'translate(' + point(i,j) + ')'">
          <circle r="10" fill="#abffdc" opacity=".25"/>
          <circle r="4" fill="#c5ffeb" stroke="#117259" stroke-width="1.5"/>
        </g>
      </svg>
    </section>
    <section class="login-side">
      <form class="login" @submit.prevent="signIn">
        <h2>登录工作空间</h2>
        <p>使用管理员分配的本地账号登录</p>
        <label for="account">账号</label>
        <div class="login-field">
          <User aria-hidden="true"/>
          <input id="account" v-model="name" maxlength="64" placeholder="请输入账号"
            autocomplete="username" required :disabled="session.busy">
        </div>
        <label for="password">密码</label>
        <div class="login-field">
          <Lock aria-hidden="true"/>
          <input id="password" v-model="password" maxlength="1024" placeholder="请输入密码"
            autocomplete="current-password" :type="visible ? 'text' : 'password'"
            required :disabled="session.busy">
          <button class="icon-button" type="button" :aria-label="visible ? '隐藏密码' : '显示密码'"
            @click="visible = !visible"><Hide v-if="visible"/><View v-else/></button>
        </div>
        <p v-if="session.error" class="notice error" role="alert">{{ session.error }}</p>
        <button class="primary enter" :disabled="session.busy || !name.trim() || !password">
          {{ session.busy ? '登录中…' : '登录' }} <ArrowRight aria-hidden="true"/>
        </button>
      </form>
    </section>
  </main>
</template>

<style scoped>
.sign-in {display:grid; grid-template-columns: 1fr 1fr; min-height:100dvh; background:white}
.cover {isolation:isolate; position:relative; overflow:hidden; padding:52px 10%; color:white;
  background:radial-gradient(ellipse at 48% 85%,#106653,transparent 60%),linear-gradient(125deg,#0c262a,#0a453b)}
.cover::before {content:""; position:absolute; inset:0; z-index:-1;
  background:radial-gradient(#b4f4d02b .9px,transparent 1px) 0 0 / 22px 22px}
.brand img {outline:1px solid #ffffff33}
.cover-title {margin-top:clamp(90px,17vh,220px)}
.cover h1 {font-size:clamp(32px,3.6vw,60px); letter-spacing:.02em; color:white; font-weight:650}
.cover p {font-size:17px; color:#c0ddd8; margin-top:16px}
.mesh {position:absolute; left:0; width:100%; height:55%; bottom:-4%; z-index:-1}
.login-side {display:grid; place-items:center; padding:36px}
.login {width:min(100%,370px)}
.login h2 {font-size:30px; letter-spacing:-.5px; margin:0 0 10px}
.login > p:not(.error) {margin:0 0 40px; font-size:15px; color:var(--muted)}
.login label {display:block; font-weight:600; margin:22px 0 9px}
.login-field {display:flex; align-items:center; gap:10px; border:1px solid #ccd6d5;
  padding:0 12px; height:48px; border-radius:9px; color:var(--muted)}
.login-field:focus-within {border-color:var(--brand); box-shadow:0 0 0 3px #11856018}
.login-field input {width:100%; min-width:0; border:none; outline:none; box-shadow:none; padding:0}
.enter {margin-top:32px; height:48px; width:100%; font-size:16px}
@media(max-width:780px){
 .sign-in {grid-template-columns:1fr; grid-template-rows:auto 1fr}
 .cover {padding:28px 7% 65px}
 .cover-title {margin-top:38px}
 .cover p {font-size:14px}
 .mesh {height:55%; bottom:-22%}
 .login-side {padding:38px 7%; align-items:start}
}
</style>
