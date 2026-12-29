/**
 * Vue Router 4 路由配置与基于 RBAC 的前置角色守卫。
 */
import { createRouter, createWebHashHistory, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { ROLE_HOME_PATH } from '@/utils/desensitize'
import { IS_STANDALONE_MODE } from '@/utils/request'

const routes = [
  {
    path: '/',
    redirect: '/login',
  },
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/LoginView.vue'),
    meta: { title: '登录与注册', public: true },
  },
  {
    path: '/student',
    component: () => import('@/layouts/MainLayout.vue'),
    meta: { requiresAuth: true, roles: ['student'] },
    children: [
      {
        path: '',
        redirect: '/student/checkins',
      },
      {
        path: 'checkins',
        name: 'StudentCheckins',
        component: () => import('@/views/student/StudentCheckins.vue'),
        meta: { title: '压力打卡', roles: ['student'] },
      },
      {
        path: 'journal-review',
        name: 'StudentJournalReview',
        component: () => import('@/views/student/StudentJournalReview.vue'),
        meta: { title: '回顾小记', roles: ['student'] },
      },
      {
        path: 'portrait',
        name: 'StudentDashboard',
        component: () => import('@/views/student/StudentDashboard.vue'),
        meta: { title: '压力画像', roles: ['student'] },
      },
      {
        path: 'assessments',
        name: 'StudentAssessments',
        component: () => import('@/views/student/StudentAssessments.vue'),
        meta: { title: '心理量表测评与报告', roles: ['student'] },
      },
      {
        path: 'assessments/:id/report',
        name: 'StudentReportDetail',
        component: () => import('@/views/student/StudentReportDetail.vue'),
        meta: { title: '测评解读报告与建议', roles: ['student'] },
      },
      {
        path: 'trends',
        name: 'StudentTrends',
        component: () => import('@/views/student/StudentTrends.vue'),
        meta: { title: '压力趋势', roles: ['student'] },
      },
      {
        path: 'study-logs',
        name: 'StudentStudyLogs',
        component: () => import('@/views/student/StudentStudyLogs.vue'),
        meta: { title: '作息与学习记录', roles: ['student'] },
      },
      {
        path: 'resources',
        name: 'StudentResources',
        component: () => import('@/views/student/StudentResources.vue'),
        meta: { title: '放松训练', roles: ['student'] },
      },
      {
        path: 'appointments',
        name: 'StudentAppointments',
        component: () => import('@/views/student/StudentAppointments.vue'),
        meta: { title: '心理咨询预约与调度', roles: ['student'] },
      },
      {
        path: 'profile',
        name: 'StudentProfile',
        component: () => import('@/views/student/StudentProfile.vue'),
        meta: { title: '备考档案与隐私设置', roles: ['student'] },
      },
    ],
  },
  {
    path: '/counselor',
    component: () => import('@/layouts/MainLayout.vue'),
    meta: { requiresAuth: true, roles: ['counselor'] },
    children: [
      {
        path: '',
        name: 'CounselorDashboard',
        component: () => import('@/views/counselor/CounselorDashboard.vue'),
        meta: { title: '预警名单与干预闭环工作台', roles: ['counselor'] },
      },
      {
        path: 'schedules',
        name: 'CounselorSchedules',
        component: () => import('@/views/counselor/CounselorSchedules.vue'),
        meta: { title: '咨询师排班与预约调度', roles: ['counselor'] },
      },
      {
        path: 'referrals',
        name: 'CounselorReferrals',
        component: () => import('@/views/counselor/CrisisReferrals.vue'),
        meta: { title: '危机事件上报与转介联动', roles: ['counselor'] },
      },
    ],
  },
  {
    path: '/admin',
    component: () => import('@/layouts/MainLayout.vue'),
    meta: { requiresAuth: true, roles: ['admin'] },
    children: [
      {
        path: '',
        name: 'AdminDashboard',
        component: () => import('@/views/admin/AdminDashboard.vue'),
        meta: { title: '群体心理态势聚合看板', roles: ['admin'] },
      },
      {
        path: 'scales',
        name: 'AdminScales',
        component: () => import('@/views/admin/AdminScales.vue'),
        meta: { title: '量表库与测评题库管理', roles: ['admin'] },
      },
      {
        path: 'scoring-model',
        name: 'AdminScoringModel',
        component: () => import('@/views/admin/AdminScoringModel.vue'),
        meta: { title: '评分模型与测评规则配置', roles: ['admin'] },
      },
      {
        path: 'warning-rules',
        name: 'AdminWarningRules',
        component: () => import('@/views/admin/AdminWarningRules.vue'),
        meta: { title: '预警阈值与分级策略配置', roles: ['admin'] },
      },
      {
        path: 'tags',
        name: 'AdminTags',
        component: () => import('@/views/admin/AdminTags.vue'),
        meta: { title: '压力画像标签体系管理', roles: ['admin'] },
      },
      {
        path: 'tickets',
        name: 'AdminTickets',
        component: () => import('@/views/counselor/CounselorDashboard.vue'),
        meta: { title: '预警工单派发监管', roles: ['admin'] },
      },
      {
        path: 'referrals',
        name: 'AdminReferrals',
        component: () => import('@/views/counselor/CrisisReferrals.vue'),
        meta: { title: '危机转介协同审核', roles: ['admin'] },
      },
      {
        path: 'resources',
        name: 'AdminResources',
        component: () => import('@/views/admin/AdminResources.vue'),
        meta: { title: '干预资源与课程内容管理', roles: ['admin'] },
      },
      {
        path: 'rbac',
        name: 'AdminRbac',
        component: () => import('@/views/admin/AdminRbac.vue'),
        meta: { title: '隐私分级与权限管控', roles: ['admin'] },
      },
      {
        path: 'audit',
        name: 'AdminAudit',
        component: () => import('@/views/admin/AdminAudit.vue'),
        meta: { title: '数据脱敏与操作审计', roles: ['admin'] },
      },
      {
        path: 'reports',
        name: 'AdminReports',
        component: () => import('@/views/admin/AdminReports.vue'),
        meta: { title: '报表统计与总结导出', roles: ['admin'] },
      },
    ],
  },
  {
    path: '/403',
    name: 'Forbidden',
    component: () => import('@/views/ForbiddenView.vue'),
    meta: { title: '暂无访问权限', public: true },
  },
  {
    path: '/:pathMatch(.*)*',
    redirect: '/login',
  },
]

const router = createRouter({
  // 独立静态托管模式使用 Hash 路由，确保任意托管平台刷新不 404 且相对静态资源始终从根路径解析
  history: IS_STANDALONE_MODE
    ? createWebHashHistory(import.meta.env.BASE_URL)
    : createWebHistory(),
  routes,
})

// 全局前置路由守卫：校验登录态与三端角色隔离
router.beforeEach(async (to, _from, next) => {
  document.title = to.meta?.title
    ? `${to.meta.title} - 备考守护`
    : '备考守护 - 考公考研压力管理平台'

  const authStore = useAuthStore()

  if (to.meta?.public) {
    if (to.path === '/login' && authStore.isLoggedIn && authStore.roleCode) {
      return next(ROLE_HOME_PATH[authStore.roleCode] || '/login')
    }
    return next()
  }

  if (!authStore.isLoggedIn) {
    return next('/login')
  }

  if (!authStore.user) {
    try {
      await authStore.fetchMe()
    } catch {
      return next('/login')
    }
  }

  const allowedRoles = to.meta?.roles
  if (Array.isArray(allowedRoles) && allowedRoles.length > 0) {
    if (!allowedRoles.includes(authStore.roleCode)) {
      return next('/403')
    }
  }

  return next()
})

export default router
