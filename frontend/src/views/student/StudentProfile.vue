<template>
  <div class="profile-grid">
    <!-- 备考档案与考试类型设置 -->
    <div class="page-card">
      <div class="card-head">
        <div>
          <h2 class="section-title" style="margin-bottom: 4px">备考档案与考试类型设置</h2>
          <p class="muted-text" style="margin: 0">
            随时调整您的目标考试类型、备考阶段与考试日期，系统将据此匹配阶段性压力提醒与解读文案。
          </p>
        </div>
        <div v-if="countdownDays !== null" class="countdown-chip">
          距目标考试 <strong>{{ countdownDays >= 0 ? countdownDays : 0 }}</strong> 天
        </div>
      </div>

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        style="margin-top: 18px"
      >
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="登录账号（不可修改）">
              <el-input :model-value="user?.username" disabled />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="真实姓名（系统自动脱敏）">
              <el-input :model-value="user?.real_name_masked" disabled />
            </el-form-item>
          </el-col>
        </el-row>

        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="展示昵称" prop="nickname">
              <el-input v-model="form.nickname" placeholder="如 明远同学" maxlength="64" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="手机号码（留空保持不变，展示保留前3后4）">
              <el-input v-model="form.phone" :placeholder="user?.phone_masked || '选填'" maxlength="32" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-row :gutter="16">
          <el-col :xs="24" :sm="8">
            <el-form-item label="考试类型" prop="exam_type">
              <el-radio-group v-model="form.exam_type" class="exam-radio">
                <el-radio-button value="postgraduate">考研</el-radio-button>
                <el-radio-button value="civil_service">考公</el-radio-button>
              </el-radio-group>
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="8">
            <el-form-item label="当前备考阶段" prop="prep_stage">
              <el-select v-model="form.prep_stage" style="width: 100%">
                <el-option label="早期准备" value="early" />
                <el-option label="中期复习" value="mid" />
                <el-option label="考前冲刺" value="sprint" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="8">
            <el-form-item label="目标考试日期">
              <el-date-picker
                v-model="form.target_exam_date"
                type="date"
                value-format="YYYY-MM-DD"
                placeholder="请选择日期"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
        </el-row>

        <el-divider content-position="left">紧急联系人（仅高危危机干预保护时联系，展示脱敏）</el-divider>

        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="紧急联系人姓名">
              <el-input
                v-model="form.emergency_contact_name"
                :placeholder="user?.emergency_contact_name_masked || '选填（留空保持不变）'"
              />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="紧急联系人手机号">
              <el-input
                v-model="form.emergency_contact_phone"
                :placeholder="user?.emergency_contact_phone_masked || '选填（留空保持不变）'"
              />
            </el-form-item>
          </el-col>
        </el-row>

        <el-button type="primary" :loading="saving" @click="saveProfile">保存备考档案</el-button>
      </el-form>
    </div>

    <!-- 隐私授权与可见范围设置 -->
    <div class="page-card">
      <h2 class="section-title" style="margin-bottom: 6px">隐私授权与可见范围设置</h2>
      <p class="muted-text" style="margin: 0 0 14px">
        您的心情日记与量表作答明细受如下自主授权策略保护；管理员态势看板始终仅输出脱敏聚合统计。
      </p>

      <div class="privacy-cards">
        <button
          v-for="opt in PRIVACY_OPTIONS"
          :key="opt.value"
          type="button"
          class="privacy-card"
          :class="{ selected: privacyLevel === opt.value }"
          @click="changePrivacy(opt.value)"
        >
          <div class="privacy-card-top">
            <strong>级别 {{ opt.value }} · {{ opt.label }}</strong>
            <el-tag v-if="privacyLevel === opt.value" size="small" type="success">当前生效</el-tag>
          </div>
          <div class="muted-text">{{ opt.desc }}</div>
        </button>
      </div>

      <el-table :data="visibilityMatrix" size="small" border style="margin-top: 16px">
        <el-table-column prop="field" label="敏感数据字段" width="140" />
        <el-table-column prop="owner" label="考生本人" />
        <el-table-column prop="counselorNormal" label="责任咨询师（绿/黄常态）" />
        <el-table-column prop="counselorAlert" label="责任咨询师（橙/红预警）" />
        <el-table-column prop="admin" label="管理员态势大屏" />
      </el-table>
    </div>
  </div>
</template>

<script setup>
/**
 * 考生端【备考档案与隐私设置】：支持完善考试类型/阶段/目标日期及三级隐私授权切换。
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import { PRIVACY_OPTIONS } from '@/utils/desensitize'

const authStore = useAuthStore()
const user = computed(() => authStore.user)
const formRef = ref(null)
const saving = ref(false)
const privacyLevel = ref(authStore.user?.privacy_level ?? 1)

const form = reactive({
  nickname: '',
  phone: '',
  exam_type: 'postgraduate',
  prep_stage: 'early',
  target_exam_date: '',
  emergency_contact_name: '',
  emergency_contact_phone: '',
})

const rules = {
  exam_type: [{ required: true, message: '请选择考试类型', trigger: 'change' }],
  prep_stage: [{ required: true, message: '请选择当前备考阶段', trigger: 'change' }],
}

const countdownDays = computed(() => {
  if (!form.target_exam_date) return null
  const target = new Date(`${form.target_exam_date}T00:00:00`)
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  return Math.ceil((target.getTime() - today.getTime()) / (24 * 60 * 60 * 1000))
})

const visibilityMatrix = computed(() => {
  const lvl = privacyLevel.value
  const normalDiary = lvl === 2 ? '明文可见（协助面谈）' : '已脱敏隐藏'
  const alertDiary = lvl === 0 ? '已脱敏隐藏' : '明文可见（支持救助）'
  return [
    { field: '真实姓名', owner: '脱敏/本人', counselorNormal: '张* / 欧阳*', counselorAlert: '张* / 欧阳*', admin: '不可见（仅聚合）' },
    { field: '手机号 / 邮箱', owner: '脱敏展示', counselorNormal: '138****8001', counselorAlert: '138****8001', admin: '不可见（仅聚合）' },
    { field: '五维画像与等级', owner: '完整可见', counselorNormal: '可见（指派工单）', counselorAlert: '可见（指派工单）', admin: '仅群体均值与分布' },
    { field: '心情日记正文', owner: '完整可见', counselorNormal: normalDiary, counselorAlert: alertDiary, admin: '不可见' },
    { field: '量表原始作答', owner: '完整可见', counselorNormal: normalDiary, counselorAlert: alertDiary, admin: '不可见' },
  ]
})

function syncFromUser() {
  const u = authStore.user
  if (!u) return
  form.nickname = u.nickname || ''
  form.exam_type = u.exam_type || 'postgraduate'
  form.prep_stage = u.prep_stage || 'early'
  form.target_exam_date = u.target_exam_date || ''
  privacyLevel.value = u.privacy_level ?? 1
}

async function saveProfile() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return
  saving.value = true
  try {
    const payload = {
      nickname: form.nickname,
      exam_type: form.exam_type,
      prep_stage: form.prep_stage,
      target_exam_date: form.target_exam_date || null,
    }
    if (form.phone.trim()) payload.phone = form.phone.trim()
    if (form.emergency_contact_name.trim()) {
      payload.emergency_contact_name = form.emergency_contact_name.trim()
    }
    if (form.emergency_contact_phone.trim()) {
      payload.emergency_contact_phone = form.emergency_contact_phone.trim()
    }
    await authStore.updateProfile(payload)
    form.phone = ''
    form.emergency_contact_name = ''
    form.emergency_contact_phone = ''
    ElMessage.success('备考档案已保存')
  } finally {
    saving.value = false
  }
}

async function changePrivacy(val) {
  if (val === privacyLevel.value) return
  await authStore.updatePrivacyLevel(val)
  privacyLevel.value = val
  ElMessage.success('隐私授权级别已更新生效')
}

onMounted(async () => {
  try {
    await authStore.fetchMe()
  } catch {
    // 沿用本地缓存
  }
  syncFromUser()
})
</script>

<style scoped>
.profile-grid {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.card-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.countdown-chip {
  padding: 8px 14px;
  border-radius: 999px;
  background: var(--brand-primary-light);
  color: var(--brand-primary);
  font-size: 13px;
}

.privacy-cards {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}

.privacy-card {
  text-align: left;
  padding: 20px 22px;
  border-radius: 22px;
  border: none;
  background: #f8f4ec;
  cursor: pointer;
  transition: all 0.22s ease;
  font-family: inherit;
}

.privacy-card:hover {
  background: #f2ece0;
  transform: translateY(-1px);
}

.privacy-card.selected {
  background: rgba(107, 144, 128, 0.14);
  box-shadow: 0 6px 18px rgba(107, 144, 128, 0.10);
}

.privacy-card-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 6px;
  color: var(--text-main);
}

@media (max-width: 900px) {
  .privacy-cards {
    grid-template-columns: 1fr;
  }
}
</style>
