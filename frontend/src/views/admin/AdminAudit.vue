<template>
  <div v-loading="loading" class="audit-wrap">
    <div class="page-card">
      <el-tabs v-model="activeTab">
        <el-tab-pane label="高敏操作审计日志" name="logs">
          <div class="toolbar">
            <div class="filters">
              <el-input v-model="filters.operator_username" placeholder="操作人账号" clearable style="width: 150px" @keyup.enter="fetchLogs(1)" />
              <el-input v-model="filters.module_name" placeholder="所属模块（如 隐私脱敏）" clearable style="width: 180px" @keyup.enter="fetchLogs(1)" />
              <el-select v-model="filters.is_high_risk" clearable placeholder="敏感级别" style="width: 120px" @change="fetchLogs(1)">
                <el-option label="高敏事件" :value="1" />
                <el-option label="普通事件" :value="0" />
              </el-select>
              <el-button plain @click="fetchLogs(1)">查询</el-button>
            </div>
          </div>

          <el-table :data="logs" stripe border size="small" style="margin-top: 12px">
            <el-table-column prop="created_at" label="时间" width="160">
              <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
            </el-table-column>
            <el-table-column prop="operator_username" label="操作人" width="105" />
            <el-table-column prop="operator_role" label="角色" width="85" />
            <el-table-column prop="module_name" label="模块" width="110" />
            <el-table-column prop="action_type" label="动作" width="150" />
            <el-table-column label="级别" width="80">
              <template #default="{ row }">
                <el-tag size="small" :type="row.is_high_risk ? 'danger' : 'info'">
                  {{ row.is_high_risk ? '高敏' : '普通' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="client_ip" label="IP" width="110" />
            <el-table-column label="脱敏摘要快照" min-width="220">
              <template #default="{ row }">
                <code class="snap-code">{{ JSON.stringify(row.detail_json || {}) }}</code>
              </template>
            </el-table-column>
          </el-table>

          <div class="pager-row">
            <el-pagination
              v-model:current-page="page"
              :page-size="15"
              :total="total"
              layout="total, prev, pager, next"
              @current-change="fetchLogs"
            />
          </div>
        </el-tab-pane>

        <el-tab-pane label="脱敏策略与在线测试台" name="sandbox">
          <p class="muted-text" style="margin-top: 0">
            实时验证系统全面脱敏基线（姓名、手机号、邮箱、紧急联系人、日记正文与量表作答明细）在不同角色与授权组合下的输出效果。
          </p>

          <el-form :model="sim" label-position="top">
            <el-row :gutter="12">
              <el-col :xs="24" :sm="8">
                <el-form-item label="示例真实姓名"><el-input v-model="sim.real_name" /></el-form-item>
              </el-col>
              <el-col :xs="24" :sm="8">
                <el-form-item label="示例手机号"><el-input v-model="sim.phone" /></el-form-item>
              </el-col>
              <el-col :xs="24" :sm="8">
                <el-form-item label="示例邮箱"><el-input v-model="sim.email" /></el-form-item>
              </el-col>
            </el-row>
            <el-row :gutter="12">
              <el-col :xs="24" :sm="6">
                <el-form-item label="查看者角色">
                  <el-select v-model="sim.viewer_role" style="width: 100%">
                    <el-option label="心理咨询师" value="counselor" />
                    <el-option label="系统管理员" value="admin" />
                    <el-option label="考生本人" value="student" />
                  </el-select>
                </el-form-item>
              </el-col>
              <el-col :xs="24" :sm="6">
                <el-form-item label="考生隐私授权">
                  <el-select v-model="sim.privacy_level" style="width: 100%">
                    <el-option label="0 - 私密" :value="0" />
                    <el-option label="1 - 预警触发可见" :value="1" />
                    <el-option label="2 - 完全授权" :value="2" />
                  </el-select>
                </el-form-item>
              </el-col>
              <el-col :xs="24" :sm="6">
                <el-form-item label="当前预警等级">
                  <el-select v-model="sim.warning_level" style="width: 100%">
                    <el-option label="0 - 正常（绿）" :value="0" />
                    <el-option label="1 - 轻度（黄）" :value="1" />
                    <el-option label="2 - 中度（橙）" :value="2" />
                    <el-option label="3 - 高危（红）" :value="3" />
                  </el-select>
                </el-form-item>
              </el-col>
              <el-col :xs="24" :sm="6">
                <el-form-item label="指派给该咨询师">
                  <el-switch v-model="sim.is_assigned_counselor" />
                </el-form-item>
              </el-col>
            </el-row>
            <el-form-item label="示例心情日记原文">
              <el-input v-model="sim.diary_text" />
            </el-form-item>
            <el-button type="primary" @click="runPreview">实时预览脱敏结果</el-button>
          </el-form>

          <el-table v-if="previewFields.length" :data="previewFields" border size="small" style="margin-top: 16px">
            <el-table-column prop="field" label="字段名" width="120" />
            <el-table-column prop="raw" label="原始值" min-width="180" />
            <el-table-column label="接口脱敏输出" min-width="230">
              <template #default="{ row }">
                <strong style="color: var(--apple-accent)">{{ row.masked }}</strong>
              </template>
            </el-table-column>
            <el-table-column prop="rule" label="生效脱敏规则" min-width="200" />
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </div>
  </div>
</template>

<script setup>
/**
 * 管理端【数据脱敏与操作审计】。
 */
import { onMounted, reactive, ref } from 'vue'
import request from '@/utils/request'

const activeTab = ref('logs')
const loading = ref(false)
const logs = ref([])
const total = ref(0)
const page = ref(1)
const filters = reactive({ operator_username: '', module_name: '', is_high_risk: '' })

const sim = reactive({
  real_name: '欧阳雪',
  phone: '13800138001',
  email: 'zmy@example.edu.cn',
  emergency_name: '欧阳军',
  emergency_phone: '13700137007',
  diary_text: '昨晚失眠到三点，感觉模考压力特别大。',
  viewer_role: 'counselor',
  privacy_level: 1,
  warning_level: 1,
  is_assigned_counselor: true,
})
const previewFields = ref([])

async function fetchLogs(targetPage = 1) {
  loading.value = true
  page.value = targetPage
  try {
    const params = { page: targetPage, page_size: 15 }
    if (filters.operator_username) params.operator_username = filters.operator_username
    if (filters.module_name) params.module_name = filters.module_name
    if (filters.is_high_risk === 0 || filters.is_high_risk === 1) params.is_high_risk = filters.is_high_risk
    const data = await request.get('/admin/audit-logs', { params })
    logs.value = data.items || []
    total.value = data.total || 0
  } finally {
    loading.value = false
  }
}

async function runPreview() {
  const data = await request.post('/admin/desensitize/preview', sim)
  previewFields.value = data.fields || []
}

function formatTime(val) {
  return val ? String(val).replace('T', ' ').slice(0, 19) : ''
}

onMounted(() => {
  fetchLogs(1)
  runPreview()
})
</script>

<style scoped>
.filters {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.snap-code {
  font-size: 11px;
  color: var(--text-secondary);
}

.pager-row {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}
</style>
