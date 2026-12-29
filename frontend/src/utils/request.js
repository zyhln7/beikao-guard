/**
 * Axios 统一请求封装模块。
 * 自动注入 JWT 访问令牌，统一解包后端 `{code, message, data, timestamp}` 响应结构，
 * 并对 401/403/网络异常进行集中中文提示与鉴权失效跳转。
 * 当启用 VITE_STANDALONE_MODE=true 时，自动切换为纯前端 localStorage 适配器，不请求后端服务。
 */
import axios from 'axios'
import { ElMessage } from 'element-plus'

export const IS_STANDALONE_MODE = import.meta.env.VITE_STANDALONE_MODE === 'true'

const TOKEN_KEY = 'esg_access_token'

export function getStoredToken() {
  return localStorage.getItem(TOKEN_KEY) || ''
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token)
  } else {
    localStorage.removeItem(TOKEN_KEY)
  }
}

const request = axios.create({
  baseURL: '/api/v1',
  timeout: 12000,
  adapter: IS_STANDALONE_MODE
    ? (config) => import('@/utils/standaloneMock').then((m) => m.standaloneAdapter(config))
    : undefined,
})

// 请求拦截器：附加 Bearer JWT 令牌
request.interceptors.request.use(
  (config) => {
    const token = getStoredToken()
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => Promise.reject(error),
)

// 响应拦截器：统一校验业务状态码并给出友好中文提示
request.interceptors.response.use(
  (response) => {
    const payload = response.data
    if (payload && typeof payload.code === 'number') {
      if (payload.code === 200) {
        return payload.data
      }
      ElMessage.error(payload.message || '请求处理失败')
      return Promise.reject(new Error(payload.message || '请求处理失败'))
    }
    return payload
  },
  (error) => {
    const status = error.response?.status
    const serverMsg = error.response?.data?.message

    if (status === 401) {
      setStoredToken('')
      localStorage.removeItem('esg_user_profile')
      ElMessage.warning(serverMsg || '登录状态已失效，请重新登录')
      if (IS_STANDALONE_MODE) {
        if (window.location.hash !== '#/login') {
          window.location.hash = '#/login'
        }
      } else if (window.location.pathname !== '/login') {
        window.location.href = '/login'
      }
    } else if (status === 403) {
      ElMessage.error(serverMsg || '当前账号无权访问该资源')
    } else if (error.code === 'ECONNABORTED') {
      ElMessage.error('请求超时，请检查后端服务是否正常运行')
    } else if (!error.response) {
      ElMessage.error('无法连接后端服务，请确认 FastAPI 服务已启动在 8000 端口')
    } else {
      ElMessage.error(serverMsg || `服务异常（状态码 ${status}）`)
    }
    return Promise.reject(error)
  },
)

export default request
