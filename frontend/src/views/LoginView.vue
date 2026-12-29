<template>
  <div class="login-page">
    <!-- 柔和暖调氛围大光晕（无冷蓝、无硬边） -->
    <div class="ambient ambient-apricot"></div>
    <div class="ambient ambient-sage"></div>

    <div class="sanctuary-shell">
      <!-- 左侧：品牌与系统功能概览 -->
      <section class="story-pane">
        <div class="geo-sun"></div>
        <div class="geo-arch"></div>
        <div class="geo-pebble"></div>

        <div class="story-inner">
          <div class="brand-row">
            <img :src="logoUrl" alt="备考守护" class="brand-emblem-img" />
            <div>
              <div class="brand-name">备考守护</div>
              <div class="brand-en">考公考研压力管理平台</div>
            </div>
          </div>

          <h1 class="story-title">
            考公考研备考压力<br />
            <span class="highlight-word">记录、评估与支持</span>平台
          </h1>

          <p class="story-desc">
            支持日常压力与情绪打卡、标准化心理量表测评、作息记录、自助放松训练与咨询预约，帮助你持续了解备考状态。
          </p>

          <div class="story-journal-note">
            <div class="note-dot"></div>
            <span>个人数据按自主隐私授权级别保护，管理端仅展示脱敏后的群体聚合统计。</span>
          </div>

          <div class="gentle-pills">
            <span class="gentle-pill">日常打卡与统计</span>
            <span class="gentle-pill">量表评估与报告</span>
            <span class="gentle-pill">分级隐私控制</span>
          </div>
        </div>
      </section>

      <!-- 右侧：登录与注册表单 -->
      <section class="form-pane">
        <div class="login-card">
          <div class="card-intro">
            <h2 class="card-title">{{ activeTab === 'login' ? '登录账号' : '考生注册' }}</h2>
            <p class="card-sub">
              {{ activeTab === 'login' ? '使用账号登录进入对应工作台' : '填写基础信息完成注册，隐私权限可随时修改' }}
            </p>
          </div>

          <!-- 圆润胶囊分段切换器 -->
          <div class="segmented-switch">
            <button
              type="button"
              class="seg-btn"
              :class="{ active: activeTab === 'login' }"
              @click="activeTab = 'login'"
            >
              账号登录
            </button>
            <button
              type="button"
              class="seg-btn"
              :class="{ active: activeTab === 'register' }"
              @click="activeTab = 'register'"
            >
              考生注册
            </button>
          </div>

          <!-- 登录表单 -->
          <el-form
            v-show="activeTab === 'login'"
            ref="loginFormRef"
            :model="loginForm"
            :rules="loginRules"
            label-position="top"
            class="auth-form"
            @keyup.enter="handleLogin"
          >
            <el-form-item label="账号" prop="username">
              <el-input
                v-model="loginForm.username"
                size="large"
                placeholder="请输入 student / counselor / admin"
                clearable
              />
            </el-form-item>
            <el-form-item label="密码" prop="password">
              <el-input
                v-model="loginForm.password"
                size="large"
                type="password"
                show-password
                placeholder="请输入密码（默认演示 123456）"
              />
            </el-form-item>
            <el-button type="primary" size="large" class="submit-btn" :loading="loading" @click="handleLogin">
              登录
            </el-button>

            <!-- 独立离线体验模式：一键直接以考生身份体验 -->
            <div v-if="IS_STANDALONE_MODE" class="standalone-box">
              <button
                type="button"
                class="quick-exp-btn"
                :disabled="loading"
                @click="enterStandaloneDemo"
              >
                以考生身份直接体验
              </button>
              <span class="standalone-hint">
                离线体验版 · 数据仅保存在本机浏览器（也可使用 student / 123456 登录）
              </span>
            </div>

            <!-- 全栈模式：三端演示账号快捷填充 -->
            <div v-else class="demo-bar">
              <span class="demo-label">演示账号快捷填充（默认密码 123456）</span>
              <div class="demo-pills">
                <button type="button" class="pill-btn" @click="fillAccount('student')">考生端</button>
                <button type="button" class="pill-btn" @click="fillAccount('counselor')">咨询师端</button>
                <button type="button" class="pill-btn" @click="fillAccount('admin')">管理端</button>
              </div>
            </div>
          </el-form>

          <!-- 注册表单 -->
          <el-form
            v-show="activeTab === 'register'"
            ref="regFormRef"
            :model="regForm"
            :rules="regRules"
            label-position="top"
            class="auth-form"
          >
            <el-row :gutter="14">
              <el-col :span="12">
                <el-form-item label="登录账号" prop="username">
                  <el-input v-model="regForm.username" placeholder="不少于 3 位" />
                </el-form-item>
              </el-col>
              <el-col :span="12">
                <el-form-item label="真实姓名" prop="real_name">
                  <el-input v-model="regForm.real_name" placeholder="展示自动脱敏" />
                </el-form-item>
              </el-col>
            </el-row>
            <el-row :gutter="14">
              <el-col :span="12">
                <el-form-item label="登录密码" prop="password">
                  <el-input v-model="regForm.password" type="password" show-password placeholder="至少 6 位" />
                </el-form-item>
              </el-col>
              <el-col :span="12">
                <el-form-item label="手机号（选填）" prop="phone">
                  <el-input v-model="regForm.phone" placeholder="保留前 3 后 4" />
                </el-form-item>
              </el-col>
            </el-row>
            <el-row :gutter="14">
              <el-col :span="12">
                <el-form-item label="考试类型" prop="exam_type">
                  <el-select v-model="regForm.exam_type" style="width: 100%">
                    <el-option label="考研" value="postgraduate" />
                    <el-option label="考公" value="civil_service" />
                  </el-select>
                </el-form-item>
              </el-col>
              <el-col :span="12">
                <el-form-item label="备考阶段" prop="prep_stage">
                  <el-select v-model="regForm.prep_stage" style="width: 100%">
                    <el-option label="早期准备" value="early" />
                    <el-option label="中期复习" value="mid" />
                    <el-option label="考前冲刺" value="sprint" />
                  </el-select>
                </el-form-item>
              </el-col>
            </el-row>
            <el-form-item label="隐私授权级别" prop="privacy_level">
              <el-select v-model="regForm.privacy_level" style="width: 100%">
                <el-option
                  v-for="opt in PRIVACY_OPTIONS"
                  :key="opt.value"
                  :label="`${opt.label} — ${opt.desc}`"
                  :value="opt.value"
                />
              </el-select>
            </el-form-item>
            <el-button type="primary" size="large" class="submit-btn" :loading="regLoading" @click="handleRegister">
              完成注册
            </el-button>
          </el-form>

          <p class="auth-footnote">
            测评与预警结果仅作自我觉察与支持参考，不替代医疗诊断<br />
            全国心理援助热线：<strong>12356</strong>
          </p>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
/**
 * 登录与考生注册页（双栏暖纸简约风格）。
 */
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import { PRIVACY_OPTIONS, ROLE_HOME_PATH } from '@/utils/desensitize'
import { IS_STANDALONE_MODE } from '@/utils/request'

const logoUrl = `${import.meta.env.BASE_URL}logo.png`

const router = useRouter()
const authStore = useAuthStore()

const activeTab = ref('login')
const loading = ref(false)
const regLoading = ref(false)
const loginFormRef = ref(null)
const regFormRef = ref(null)

const loginForm = reactive({
  username: 'student',
  password: '',
})

const regForm = reactive({
  username: '',
  password: '',
  real_name: '',
  phone: '',
  exam_type: 'postgraduate',
  prep_stage: 'early',
  privacy_level: 1,
})

const loginRules = {
  username: [{ required: true, message: '请输入登录账号', trigger: 'blur' }],
  password: [{ required: true, message: '请输入登录密码', trigger: 'blur' }],
}

const regRules = {
  username: [
    { required: true, message: '请输入登录账号', trigger: 'blur' },
    { min: 3, message: '账号至少 3 个字符', trigger: 'blur' },
  ],
  real_name: [{ required: true, message: '请输入真实姓名', trigger: 'blur' }],
  password: [
    { required: true, message: '请输入登录密码', trigger: 'blur' },
    { min: 6, message: '密码至少 6 个字符', trigger: 'blur' },
  ],
  exam_type: [{ required: true, message: '请选择考试类型', trigger: 'change' }],
}

function fillAccount(username) {
  activeTab.value = 'login'
  loginForm.username = username
  loginForm.password = '123456'
}

/** 离线体验版：一键以默认考生账号进入系统 */
async function enterStandaloneDemo() {
  loading.value = true
  try {
    const user = await authStore.login('student', '123456')
    ElMessage.success(`已进入考生体验模式（数据仅保存在本地）`)
    router.push(ROLE_HOME_PATH[user.role_code] || '/student/checkins')
  } finally {
    loading.value = false
  }
}

async function handleLogin() {
  const valid = await loginFormRef.value?.validate().catch(() => false)
  if (!valid) return

  loading.value = true
  try {
    const user = await authStore.login(loginForm.username, loginForm.password)
    ElMessage.success(`欢迎回来，${user.real_name_masked || user.username}`)
    router.push(ROLE_HOME_PATH[user.role_code] || '/student/checkins')
  } finally {
    loading.value = false
  }
}

async function handleRegister() {
  const valid = await regFormRef.value?.validate().catch(() => false)
  if (!valid) return

  regLoading.value = true
  try {
    await authStore.registerStudent({
      username: regForm.username,
      password: regForm.password,
      real_name: regForm.real_name,
      phone: regForm.phone || null,
      exam_type: regForm.exam_type,
      prep_stage: regForm.prep_stage,
      privacy_level: regForm.privacy_level,
    })
    ElMessage.success('注册成功，请登录')
    loginForm.username = regForm.username
    loginForm.password = ''
    activeTab.value = 'login'
  } finally {
    regLoading.value = false
  }
}
</script>

<style scoped>
.login-page {
  position: relative;
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 36px 28px;
  overflow: hidden;
}

.ambient {
  position: absolute;
  border-radius: 50%;
  filter: blur(95px);
  pointer-events: none;
  z-index: 0;
}

.ambient-apricot {
  width: 520px;
  height: 520px;
  top: -120px;
  left: -80px;
  background: radial-gradient(circle, rgba(221, 161, 126, 0.28) 0%, transparent 72%);
}

.ambient-sage {
  width: 520px;
  height: 520px;
  bottom: -140px;
  right: -60px;
  background: radial-gradient(circle, rgba(107, 144, 128, 0.22) 0%, transparent 72%);
}

/* 翻开的手账双栏布局 */
.sanctuary-shell {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 1020px;
  display: grid;
  grid-template-columns: 1.08fr 0.92fr;
  background: #f6f1e8;
  border-radius: 34px;
  overflow: hidden;
  box-shadow: 0 24px 70px rgba(74, 65, 55, 0.08);
}

/* 左侧：品牌说明与几何装饰 */
.story-pane {
  position: relative;
  padding: 52px 48px;
  background: linear-gradient(155deg, #f9f3e9 0%, #f1eadf 100%);
  display: flex;
  align-items: center;
  overflow: hidden;
}

.geo-sun {
  position: absolute;
  width: 220px;
  height: 220px;
  border-radius: 50%;
  top: -54px;
  right: -36px;
  background: radial-gradient(circle at 40% 40%, #f4dfc0 0%, rgba(232, 201, 138, 0.25) 70%);
  pointer-events: none;
}

.geo-arch {
  position: absolute;
  width: 240px;
  height: 180px;
  bottom: -48px;
  left: -40px;
  border-radius: 140px 140px 40px 40px;
  background: rgba(107, 144, 128, 0.14);
  pointer-events: none;
}

.geo-pebble {
  position: absolute;
  width: 118px;
  height: 118px;
  bottom: 42px;
  right: 36px;
  border-radius: 56% 44% 60% 40% / 48% 58% 42% 52%;
  background: rgba(221, 161, 126, 0.18);
  pointer-events: none;
}

.story-inner {
  position: relative;
  z-index: 1;
}

.brand-row {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-bottom: 34px;
}

.brand-emblem-img {
  width: 52px;
  height: 52px;
  object-fit: contain;
  flex-shrink: 0;
  display: block;
}

.brand-name {
  font-size: 18px;
  font-weight: 600;
  color: var(--text-main);
  letter-spacing: 0.02em;
}

.brand-en {
  font-size: 12.5px;
  color: var(--text-secondary);
  margin-top: 2px;
}

.story-title {
  margin: 0 0 20px;
  font-size: 31px;
  font-weight: 600;
  line-height: 1.48;
  letter-spacing: 0.01em;
  color: var(--text-main);
}

.highlight-word {
  color: #557668;
  background: linear-gradient(180deg, transparent 62%, rgba(232, 201, 138, 0.45) 62%);
  padding: 0 3px;
  border-radius: 4px;
}

.story-desc {
  margin: 0 0 28px;
  font-size: 14.5px;
  line-height: 1.85;
  color: var(--text-body);
  max-width: 420px;
}

.story-journal-note {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 18px 20px;
  border-radius: 22px;
  background: rgba(255, 253, 249, 0.72);
  color: #6b6157;
  font-size: 13.5px;
  line-height: 1.75;
  margin-bottom: 28px;
  max-width: 410px;
}

.note-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #dda17e;
  margin-top: 8px;
  flex-shrink: 0;
}

.gentle-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.gentle-pill {
  padding: 6px 15px;
  border-radius: 999px;
  background: rgba(255, 253, 249, 0.68);
  color: #6f665d;
  font-size: 12.5px;
}

/* 右侧：安静舒展的暖白登录页 */
.form-pane {
  padding: 36px;
  background: #fffdf9;
  display: flex;
  align-items: center;
  justify-content: center;
}

.login-card {
  width: 100%;
  max-width: 390px;
}

.card-intro {
  margin-bottom: 24px;
}

.card-title {
  margin: 0 0 6px;
  font-size: 23px;
  font-weight: 600;
  color: var(--text-main);
  letter-spacing: 0.01em;
}

.card-sub {
  margin: 0;
  font-size: 13.5px;
  color: var(--text-secondary);
}

/* 胶囊分段切换器 */
.segmented-switch {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  padding: 5px;
  border-radius: 999px;
  background: #f3ede3;
  margin-bottom: 24px;
}

.seg-btn {
  border: none;
  background: transparent;
  padding: 9px 0;
  border-radius: 999px;
  font-size: 13.5px;
  font-weight: 500;
  color: var(--text-secondary);
  cursor: pointer;
  transition: all 0.24s ease;
  font-family: inherit;
}

.seg-btn.active {
  background: #fffdf9;
  color: #557668;
  font-weight: 600;
  box-shadow: 0 4px 12px rgba(74, 65, 55, 0.07);
}

.auth-form :deep(.el-form-item__label) {
  font-size: 13px;
  font-weight: 500;
  color: var(--text-body);
  padding-bottom: 6px;
}

.auth-form :deep(.el-form-item) {
  margin-bottom: 18px;
}

.submit-btn {
  width: 100%;
  height: 46px;
  margin-top: 8px;
  font-size: 15px;
  font-weight: 500;
}

.standalone-box {
  margin-top: 18px;
  padding-top: 16px;
  border-top: 1px dashed #ece5da;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
}

.quick-exp-btn {
  width: 100%;
  height: 44px;
  border: none;
  border-radius: 999px;
  background: rgba(93, 138, 123, 0.14);
  color: #45695c;
  font-size: 14.5px;
  font-weight: 600;
  font-family: inherit;
  cursor: pointer;
  transition: background-color 0.2s ease, transform 0.16s ease;
}

.quick-exp-btn:hover:not(:disabled) {
  background: rgba(93, 138, 123, 0.22);
}

.quick-exp-btn:active:not(:disabled) {
  transform: scale(0.98);
}

.quick-exp-btn:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}

.standalone-hint {
  font-size: 12px;
  color: var(--text-secondary);
  text-align: center;
  line-height: 1.6;
}

.demo-bar {
  margin-top: 24px;
  padding-top: 18px;
  border-top: 1px dashed #ece5da;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
}

.demo-label {
  font-size: 12.5px;
  color: var(--text-secondary);
}

.demo-pills {
  display: flex;
  gap: 10px;
}

.pill-btn {
  border: none;
  background: #f6f1e8;
  padding: 7px 17px;
  border-radius: 999px;
  font-size: 12.5px;
  font-weight: 500;
  color: var(--text-body);
  cursor: pointer;
  transition: all 0.2s ease;
  font-family: inherit;
}

.pill-btn:hover {
  background: rgba(107, 144, 128, 0.16);
  color: #557668;
}

.pill-btn:active {
  transform: scale(0.97);
}

.auth-footnote {
  margin: 24px 0 0;
  text-align: center;
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.75;
}

.auth-footnote strong {
  color: #b06259;
  font-weight: 600;
}

@media (max-width: 860px) {
  .sanctuary-shell {
    grid-template-columns: 1fr;
    max-width: 480px;
  }

  .story-pane {
    padding: 34px 28px;
  }

  .story-title {
    font-size: 24px;
  }

  .story-journal-note,
  .geo-pebble {
    display: none;
  }

  .form-pane {
    padding: 30px 24px;
  }
}
</style>
