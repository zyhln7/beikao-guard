<template>
  <div v-loading="loading" class="rules-wrap">
    <div class="page-card">
      <div class="head-row">
        <div>
          <h2 class="section-title" style="margin-bottom: 4px">预警阈值与四级动态策略配置</h2>
          <p class="muted-text" style="margin: 0">
            统一采用温和语义四级配色（正常绿 / 轻度关注黄 / 中度预警橙 / 高危危机红）；高危一票否决规则高于分值区间判定。
          </p>
        </div>
        <el-button type="primary" @click="openForm(null)">新增规则</el-button>
      </div>

      <el-table :data="rules" stripe border style="margin-top: 14px">
        <el-table-column label="预警分级" width="125">
          <template #default="{ row }">
            <span class="risk-badge" :class="`risk-${row.warning_level}`">{{ row.warning_label }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="rule_name" label="规则名称" min-width="150" />
        <el-table-column label="指数区间" width="100">
          <template #default="{ row }">{{ row.score_min }}~{{ row.score_max }}</template>
        </el-table-column>
        <el-table-column label="滑动窗口" width="130">
          <template #default="{ row }">
            {{ row.window_days }} 天
            <span v-if="row.consecutive_days > 0" class="muted-text">/ 连续{{ row.consecutive_days }}天</span>
          </template>
        </el-table-column>
        <el-table-column label="一票否决" width="90">
          <template #default="{ row }">
            <el-tag v-if="row.is_veto_rule === 1" size="small" type="danger">强熔断</el-tag>
            <span v-else class="muted-text">否</span>
          </template>
        </el-table-column>
        <el-table-column prop="auto_action" label="自动联动动作" min-width="170" />
        <el-table-column prop="care_message_template" label="温和关爱文案模板" min-width="220" show-overflow-tooltip />
        <el-table-column label="启用" width="75">
          <template #default="{ row }">
            <el-switch :model-value="row.is_enabled === 1" @change="(val) => toggleStatus(row, val ? 1 : 0)" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="80" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="primary" link @click="openForm(row)">编辑</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <el-dialog v-model="dialogVisible" :title="editingId ? '编辑预警分级策略' : '新增预警分级策略'" width="580px">
      <el-form :model="form" label-position="top">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="规则编码">
              <el-input v-model="form.rule_code" :disabled="Boolean(editingId)" placeholder="如 RULE_ORANGE_SLEEP" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="规则名称">
              <el-input v-model="form.rule_name" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="12">
          <el-col :span="8">
            <el-form-item label="目标预警等级">
              <el-select v-model="form.warning_level" style="width: 100%">
                <el-option label="0 - 正常（绿）" :value="0" />
                <el-option label="1 - 轻度关注（黄）" :value="1" />
                <el-option label="2 - 中度预警（橙）" :value="2" />
                <el-option label="3 - 高危危机（红）" :value="3" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="指数下限（含）">
              <el-input-number v-model="form.score_min" :min="0" :max="100" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="指数上限">
              <el-input-number v-model="form.score_max" :min="0" :max="100" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="12">
          <el-col :span="8">
            <el-form-item label="滑动窗口（天）">
              <el-input-number v-model="form.window_days" :min="1" :max="30" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="连续异常天数">
              <el-input-number v-model="form.consecutive_days" :min="0" :max="30" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="一票否决危机熔断">
              <el-switch v-model="form.is_veto_rule" :active-value="1" :inactive-value="0" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="自动联动响应动作">
          <el-input v-model="form.auto_action" maxlength="128" />
        </el-form-item>
        <el-form-item label="温和关爱提醒文案模板">
          <el-input v-model="form.care_message_template" type="textarea" :rows="3" maxlength="500" />
        </el-form-item>
        <el-form-item label="扩展条件 JSON（如 sleep_abnormal_days_gte / rise_days_gte）">
          <el-input v-model="conditionText" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitForm">保存策略</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/**
 * 管理端【预警阈值与分级策略配置】。
 */
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import request from '@/utils/request'

const loading = ref(false)
const saving = ref(false)
const rules = ref([])
const dialogVisible = ref(false)
const editingId = ref(null)
const conditionText = ref('{}')

const form = reactive({
  rule_code: '',
  rule_name: '',
  warning_level: 1,
  score_min: 60,
  score_max: 75,
  window_days: 7,
  consecutive_days: 0,
  is_veto_rule: 0,
  auto_action: '',
  care_message_template: '',
})

async function fetchRules() {
  loading.value = true
  try {
    const data = await request.get('/admin/warning-rules')
    rules.value = data.items || []
  } finally {
    loading.value = false
  }
}

function openForm(row) {
  editingId.value = row ? row.id : null
  if (row) {
    Object.assign(form, {
      rule_code: row.rule_code,
      rule_name: row.rule_name,
      warning_level: row.warning_level,
      score_min: row.score_min,
      score_max: row.score_max,
      window_days: row.window_days,
      consecutive_days: row.consecutive_days,
      is_veto_rule: row.is_veto_rule,
      auto_action: row.auto_action,
      care_message_template: row.care_message_template,
    })
    conditionText.value = JSON.stringify(row.condition_json || {}, null, 2)
  } else {
    Object.assign(form, {
      rule_code: '',
      rule_name: '',
      warning_level: 1,
      score_min: 60,
      score_max: 75,
      window_days: 7,
      consecutive_days: 3,
      is_veto_rule: 0,
      auto_action: '站内关怀提醒并推送减压课程',
      care_message_template: '',
    })
    conditionText.value = '{}'
  }
  dialogVisible.value = true
}

async function submitForm() {
  let parsedCond = {}
  try {
    parsedCond = conditionText.value.trim() ? JSON.parse(conditionText.value) : {}
  } catch {
    ElMessage.error('扩展条件 JSON 格式不正确，请检查引号与逗号')
    return
  }
  saving.value = true
  try {
    const payload = { ...form, condition_json: parsedCond }
    if (editingId.value) {
      await request.put(`/admin/warning-rules/${editingId.value}`, payload)
      ElMessage.success('预警策略已更新')
    } else {
      await request.post('/admin/warning-rules', payload)
      ElMessage.success('预警策略已创建')
    }
    dialogVisible.value = false
    await fetchRules()
  } finally {
    saving.value = false
  }
}

async function toggleStatus(row, target) {
  await request.patch(`/admin/warning-rules/${row.id}/status`, { is_enabled: target })
  ElMessage.success(target === 1 ? '规则已启用' : '规则已停用')
  await fetchRules()
}

onMounted(fetchRules)
</script>

<style scoped>
.head-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
</style>
