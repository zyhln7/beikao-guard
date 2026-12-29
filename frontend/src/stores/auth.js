/**
 * Pinia 认证与当前用户状态管理 Store。
 */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import request, { getStoredToken, setStoredToken } from '@/utils/request'

const USER_CACHE_KEY = 'esg_user_profile'

function loadCachedUser() {
  try {
    const raw = localStorage.getItem(USER_CACHE_KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

export const useAuthStore = defineStore('auth', () => {
  const token = ref(getStoredToken())
  const user = ref(loadCachedUser())

  const isLoggedIn = computed(() => Boolean(token.value))
  const roleCode = computed(() => user.value?.role_code || '')

  /** 更新本地持久化的用户信息 */
  function saveUser(profile) {
    user.value = profile
    if (profile) {
      localStorage.setItem(USER_CACHE_KEY, JSON.stringify(profile))
    } else {
      localStorage.removeItem(USER_CACHE_KEY)
    }
  }

  /** 调用登录接口并保存令牌与脱敏用户信息 */
  async function login(username, password) {
    const data = await request.post('/auth/login', { username, password })
    token.value = data.access_token
    setStoredToken(data.access_token)
    saveUser(data.user)
    return data.user
  }

  /** 考生自主注册 */
  async function registerStudent(formData) {
    return request.post('/auth/register', formData)
  }

  /** 拉取最新个人信息（页面刷新时校验登录态有效性） */
  async function fetchMe() {
    if (!token.value) return null
    const profile = await request.get('/auth/me')
    saveUser(profile)
    return profile
  }

  /** 考生更新隐私授权可见级别 */
  async function updatePrivacyLevel(privacyLevel) {
    const profile = await request.put('/auth/privacy', { privacy_level: privacyLevel })
    saveUser(profile)
    return profile
  }

  /** 更新个人备考档案与考试类型设置 */
  async function updateProfile(formData) {
    const profile = await request.put('/auth/profile', formData)
    saveUser(profile)
    return profile
  }

  /** 安全退出登录并清理令牌缓存 */
  async function logout() {
    try {
      if (token.value) {
        await request.post('/auth/logout')
      }
    } catch {
      // 后端不可达时仍清理本地状态，保证用户可正常登出
    } finally {
      token.value = ''
      setStoredToken('')
      saveUser(null)
    }
  }

  return {
    token,
    user,
    isLoggedIn,
    roleCode,
    login,
    registerStudent,
    fetchMe,
    updatePrivacyLevel,
    updateProfile,
    logout,
  }
})
