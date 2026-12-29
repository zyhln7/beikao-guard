<template>
  <div class="forbidden-page">
    <div class="page-card forbidden-card">
      <div class="code">403</div>
      <h2>暂无访问权限</h2>
      <p class="muted-text">
        您当前登录的角色无权访问该端页面。系统基于 RBAC 实施严格的角色隔离与隐私保护。
      </p>
      <el-button type="primary" @click="goHome">返回我的工作台</el-button>
    </div>
  </div>
</template>

<script setup>
/**
 * 403 无权限访问提示页。
 */
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { ROLE_HOME_PATH } from '@/utils/desensitize'

const router = useRouter()
const authStore = useAuthStore()

function goHome() {
  router.push(ROLE_HOME_PATH[authStore.roleCode] || '/login')
}
</script>

<style scoped>
.forbidden-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
}

.forbidden-card {
  max-width: 440px;
  text-align: center;
  padding: 46px 36px;
}

.code {
  font-size: 62px;
  font-weight: 600;
  letter-spacing: 0.02em;
  color: var(--warm-sage);
}
</style>
