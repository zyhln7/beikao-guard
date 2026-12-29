<template>
  <div class="layout-shell">
    <!-- 移动端抽屉导航 -->
    <el-drawer v-model="drawerVisible" direction="ltr" size="272px" :with-header="false">
      <div class="aside-inner">
        <div class="brand-box">
          <img :src="logoUrl" alt="备考守护" class="brand-logo-img" />
          <div class="brand-text">
            <div class="brand-title">备考守护</div>
            <div class="brand-sub">考公考研压力管理平台</div>
          </div>
        </div>
        <nav class="aside-nav">
          <div class="nav-group-label">{{ currentRoleMeta.groupLabel }}</div>
          <router-link
            v-for="item in currentRoleMeta.menus"
            :key="item.path"
            :to="item.path"
            class="nav-item"
            :class="{ active: isActivePath(item.path) }"
            @click="drawerVisible = false"
          >
            <el-icon><component :is="item.icon" /></el-icon>
            <span>{{ item.title }}</span>
          </router-link>
        </nav>
        <div class="hotline-box">
          <div class="hotline-title">心理援助热线</div>
          <div class="hotline-text">全国心理援助热线 <strong>12356</strong></div>
          <div class="hotline-text">希望24热线 <strong>400-161-9995</strong></div>
        </div>
      </div>
    </el-drawer>

    <!-- 桌面端温润燕麦纸感侧边栏（无锐利描边） -->
    <aside class="layout-aside no-print">
      <div class="aside-inner">
        <div class="brand-box">
          <img :src="logoUrl" alt="备考守护" class="brand-logo-img" />
          <div class="brand-text">
            <div class="brand-title">备考守护</div>
            <div class="brand-sub">考公考研压力管理平台</div>
          </div>
        </div>

        <nav class="aside-nav">
          <div class="nav-group-label">{{ currentRoleMeta.groupLabel }}</div>
          <router-link
            v-for="item in currentRoleMeta.menus"
            :key="item.path"
            :to="item.path"
            class="nav-item"
            :class="{ active: isActivePath(item.path) }"
          >
            <el-icon><component :is="item.icon" /></el-icon>
            <span>{{ item.title }}</span>
          </router-link>
        </nav>

        <div class="hotline-box">
          <div class="hotline-title">心理援助热线</div>
          <div class="hotline-text">全国热线 <strong>12356</strong></div>
          <div class="hotline-text">希望24热线 <strong>400-161-9995</strong></div>
        </div>
      </div>
    </aside>

    <!-- 右侧主内容列 -->
    <div class="layout-main">
      <!-- 柔和暖白顶栏 -->
      <header class="layout-header no-print">
        <div class="header-left">
          <el-button class="mobile-menu-btn" text circle @click="drawerVisible = true">
            <el-icon size="20"><Menu /></el-icon>
          </el-button>
          <div class="heading-wrap">
            <h1 class="page-heading">{{ route.meta?.title || '工作台' }}</h1>
          </div>
        </div>
        <div class="header-right">
          <el-badge :value="unreadCount" :hidden="unreadCount === 0" :max="99">
            <el-button circle class="bell-btn" title="站内关怀消息" @click="openMessageDrawer">
              <el-icon><Bell /></el-icon>
            </el-button>
          </el-badge>
          <div class="user-pill">
            <span class="role-dot"></span>
            <span class="role-name">{{ user?.role_label || '已登录' }}</span>
            <span class="user-divider"></span>
            <span class="user-chip">
              {{ user?.real_name_masked || user?.username }} · {{ user?.phone_masked || '未绑手机' }}
            </span>
          </div>
          <el-button size="small" plain class="logout-btn" @click="handleLogout">退出</el-button>
        </div>
      </header>

      <!-- 站内消息提醒抽屉 -->
      <el-drawer v-model="msgDrawerVisible" title="消息提醒" size="min(92vw, 420px)">
        <div class="msg-drawer-head">
          <span class="muted-text">未读消息 {{ unreadCount }} 条</span>
          <el-button size="small" type="primary" link :disabled="unreadCount === 0" @click="markAllRead">
            全部标为已读
          </el-button>
        </div>
        <div v-if="messages.length" class="drawer-msg-list">
          <div
            v-for="m in messages"
            :key="m.id"
            class="drawer-msg-item"
            :class="{ unread: !m.is_read }"
            @click="!m.is_read && markOneRead(m)"
          >
            <div class="drawer-msg-title">
              <span>{{ m.title }}</span>
              <el-tag v-if="!m.is_read" size="small" type="warning">未读</el-tag>
            </div>
            <div class="muted-text">{{ m.content }}</div>
            <div class="drawer-msg-time">{{ formatTime(m.created_at) }}</div>
          </div>
        </div>
        <el-empty v-else description="暂无消息" />
      </el-drawer>

      <main class="layout-content">
        <router-view />
        <footer class="disclaimer-bar no-print">
          说明：本系统量表评分、压力画像与预警分级仅用于备考阶段自我觉察与支持参考，不能替代正规医疗机构诊断。
        </footer>
      </main>
    </div>
  </div>
</template>

<script setup>
/**
 * 三端通用温暖疗愈风（Warm Paper / Sanctuary）框架布局。
 */
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import request from '@/utils/request'

const logoUrl = `${import.meta.env.BASE_URL}logo.png`

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const drawerVisible = ref(false)
const msgDrawerVisible = ref(false)
const messages = ref([])
const unreadCount = ref(0)

const user = computed(() => authStore.user)

const ROLE_MENU_CONFIG = {
  student: {
    groupLabel: '考生端',
    menus: [
      { path: '/student/checkins', title: '压力打卡', icon: 'EditPen' },
      { path: '/student/journal-review', title: '回顾小记', icon: 'Notebook' },
      { path: '/student/assessments', title: '量表测评', icon: 'DocumentChecked' },
      { path: '/student/study-logs', title: '作息记录', icon: 'Timer' },
      { path: '/student/resources', title: '放松训练', icon: 'Headset' },
      { path: '/student/appointments', title: '咨询预约', icon: 'Calendar' },
      { path: '/student/trends', title: '压力趋势', icon: 'TrendCharts' },
      { path: '/student/portrait', title: '压力画像', icon: 'DataAnalysis' },
      { path: '/student/profile', title: '档案与隐私', icon: 'User' },
    ],
    plannedModules: [],
  },
  counselor: {
    groupLabel: '咨询师端',
    menus: [
      { path: '/counselor', title: '预警名单与干预闭环', icon: 'Warning' },
      { path: '/counselor/schedules', title: '排班与预约调度', icon: 'Calendar' },
      { path: '/counselor/referrals', title: '危机上报与转介', icon: 'FirstAidKit' },
    ],
    plannedModules: [],
  },
  admin: {
    groupLabel: '系统管理端',
    menus: [
      { path: '/admin', title: '群体态势聚合看板', icon: 'DataBoard' },
      { path: '/admin/tickets', title: '预警工单派发监管', icon: 'Tickets' },
      { path: '/admin/referrals', title: '危机转介协同审核', icon: 'FirstAidKit' },
      { path: '/admin/scales', title: '量表库与题库管理', icon: 'Collection' },
      { path: '/admin/scoring-model', title: '评分模型与规则', icon: 'Operation' },
      { path: '/admin/warning-rules', title: '预警阈值与策略', icon: 'Bell' },
      { path: '/admin/tags', title: '画像标签体系', icon: 'PriceTag' },
      { path: '/admin/resources', title: '资源与课程管理', icon: 'Reading' },
      { path: '/admin/rbac', title: '隐私分级与权限', icon: 'Lock' },
      { path: '/admin/audit', title: '脱敏与操作审计', icon: 'View' },
      { path: '/admin/reports', title: '统计报表与导出', icon: 'Download' },
    ],
    plannedModules: [],
  },
}

const currentRoleMeta = computed(
  () => ROLE_MENU_CONFIG[authStore.roleCode] || ROLE_MENU_CONFIG.student,
)

function isActivePath(targetPath) {
  return route.path === targetPath
}

async function loadMessages() {
  try {
    const data = await request.get('/messages')
    messages.value = data.items || []
    unreadCount.value = data.unread_count || 0
  } catch {
    // 静默忽略，避免未连接时弹出多次提示
  }
}

async function openMessageDrawer() {
  msgDrawerVisible.value = true
  await loadMessages()
}

async function markOneRead(msg) {
  await request.patch(`/messages/${msg.id}/read`)
  msg.is_read = true
  unreadCount.value = Math.max(0, unreadCount.value - 1)
}

async function markAllRead() {
  await request.post('/messages/read-all')
  messages.value.forEach((m) => (m.is_read = true))
  unreadCount.value = 0
  ElMessage.success('已全部标为已读')
}

function formatTime(val) {
  return val ? String(val).replace('T', ' ').slice(0, 16) : ''
}

async function handleLogout() {
  await authStore.logout()
  ElMessage.success('已退出登录')
  router.push('/login')
}

onMounted(loadMessages)
</script>

<style scoped>
.layout-shell {
  display: flex;
  min-height: 100vh;
  padding: 20px;
  gap: 22px;
}

/* 温润燕麦暖纸侧边栏（去边框、去 blur） */
.layout-aside {
  width: 252px;
  flex-shrink: 0;
  position: sticky;
  top: 20px;
  height: calc(100vh - 40px);
  background: rgba(255, 253, 249, 0.92);
  border-radius: 28px;
  box-shadow: 0 10px 32px rgba(74, 65, 55, 0.055);
  padding: 24px 16px;
}

.aside-inner {
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow-y: auto;
}

.brand-box {
  display: flex;
  align-items: center;
  gap: 13px;
  padding: 2px 10px 20px;
  border-bottom: 1px solid #ece6dd;
}

.brand-logo-img {
  width: 40px;
  height: 40px;
  object-fit: contain;
  flex-shrink: 0;
  display: block;
}

.brand-title {
  font-size: 15.5px;
  font-weight: 600;
  letter-spacing: 0.02em;
  color: var(--text-main);
}

.brand-sub {
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 2px;
}

.aside-nav {
  flex: 1;
  padding-top: 20px;
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.nav-group-label {
  font-size: 11.5px;
  font-weight: 500;
  letter-spacing: 0.04em;
  color: var(--text-tertiary);
  padding: 0 14px 10px;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 11px 16px;
  border-radius: 999px;
  font-size: 14px;
  font-weight: 500;
  color: var(--text-body);
  text-decoration: none;
  transition: background-color 0.22s ease, color 0.22s ease;
}

.nav-item:hover {
  background: #f5efe6;
  color: var(--text-main);
}

.nav-item.active {
  background: rgba(107, 144, 128, 0.14);
  color: #4f7263;
  font-weight: 600;
}

.hotline-box {
  margin-top: 16px;
  padding: 16px 18px;
  border-radius: 22px;
  background: #fbf3ea;
  font-size: 12px;
  color: #7c6f64;
}

.hotline-title {
  font-weight: 600;
  color: #b47551;
  margin-bottom: 6px;
}

.hotline-text {
  line-height: 1.75;
  font-variant-numeric: tabular-nums;
}

.hotline-text strong {
  color: var(--text-main);
  font-weight: 600;
}

/* 右侧主区域 */
.layout-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 22px;
}

/* 温润暖白顶栏 */
.layout-header {
  min-height: 70px;
  padding: 10px 24px 10px 26px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  position: sticky;
  top: 20px;
  z-index: 20;
  background: rgba(255, 253, 249, 0.94);
  border-radius: 24px;
  box-shadow: 0 8px 28px rgba(74, 65, 55, 0.048);
}

.header-left {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.heading-wrap {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 12px;
}

.mobile-menu-btn {
  display: none;
}

.page-heading {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
  letter-spacing: 0.01em;
  color: var(--text-main);
}

.gentle-greeting {
  font-size: 13px;
  color: #8e857b;
  padding: 3px 12px;
  border-radius: 999px;
  background: #f6f1e8;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}

.bell-btn {
  background: #f6f1e8 !important;
  border: none !important;
  color: var(--text-body) !important;
}

.bell-btn:hover {
  background: #efe8dc !important;
}

.user-pill {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 7px 16px;
  border-radius: 999px;
  background: #f6f1e8;
  font-size: 12.5px;
}

.role-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--warm-sage);
}

.role-name {
  font-weight: 600;
  color: var(--text-main);
}

.user-divider {
  width: 1px;
  height: 12px;
  background: #dcd4c8;
}

.user-chip {
  color: var(--text-secondary);
  font-variant-numeric: tabular-nums;
}

.logout-btn {
  padding: 6px 16px !important;
}

.layout-content {
  flex: 1;
  min-width: 0;
  padding-bottom: 14px;
}

.disclaimer-bar {
  margin-top: 26px;
  padding: 14px 20px;
  border-radius: 999px;
  background: rgba(255, 253, 249, 0.72);
  color: var(--text-secondary);
  font-size: 12.5px;
  text-align: center;
  line-height: 1.7;
}

/* 消息抽屉内部暖纸卡片 */
.msg-drawer-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.drawer-msg-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.drawer-msg-item {
  padding: 16px 18px;
  border-radius: 20px;
  background: #f8f4ec;
  cursor: pointer;
  transition: transform 0.2s ease, background-color 0.2s ease;
}

.drawer-msg-item:hover {
  transform: translateY(-1px);
  background: #f3ece1;
}

.drawer-msg-item.unread {
  background: #eef4f0;
}

.drawer-msg-title {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-main);
  margin-bottom: 6px;
}

.drawer-msg-time {
  font-size: 11.5px;
  color: var(--text-tertiary);
  margin-top: 8px;
}

@media (max-width: 960px) {
  .layout-shell {
    padding: 12px;
    gap: 14px;
  }

  .layout-aside {
    display: none;
  }

  .layout-header {
    top: 10px;
    padding: 10px 14px;
    min-height: 58px;
    border-radius: 20px;
  }

  .page-heading {
    font-size: 16px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .mobile-menu-btn {
    display: inline-flex;
  }

  .gentle-greeting,
  .user-divider,
  .user-chip {
    display: none;
  }

  .disclaimer-bar {
    border-radius: 20px;
    padding: 12px 14px;
    font-size: 12px;
  }
}

@media (max-width: 520px) {
  .user-pill {
    display: none;
  }
}

@media print {
  .no-print {
    display: none !important;
  }

  .layout-shell {
    padding: 0;
  }
}
</style>
