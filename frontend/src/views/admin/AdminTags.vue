<template>
  <div v-loading="loading" class="tags-wrap">
    <div class="page-card">
      <div class="toolbar">
        <div class="filters">
          <el-input v-model="filters.keyword" placeholder="搜索标签名称或编码" clearable style="width: 210px" @keyup.enter="fetchTags" />
          <el-select v-model="filters.category" clearable placeholder="标签分类" style="width: 140px" @change="fetchTags">
            <el-option label="情绪体验" value="emotion" />
            <el-option label="生理作息" value="sleep" />
            <el-option label="认知归因" value="cognition" />
            <el-option label="考期特征" value="stage" />
          </el-select>
          <el-button plain @click="fetchTags">筛选</el-button>
        </div>
        <el-button type="primary" @click="openForm(null)">新增画像标签</el-button>
      </div>

      <el-table :data="tags" stripe border style="margin-top: 14px">
        <el-table-column prop="tag_name" label="标签名称" min-width="140" />
        <el-table-column prop="tag_code" label="标签编码" width="165" />
        <el-table-column prop="category_label" label="分类" width="95" />
        <el-table-column prop="weight" label="权重" width="70" />
        <el-table-column label="关联风险提示" width="120">
          <template #default="{ row }">
            <span class="risk-badge" :class="`risk-${row.risk_hint_level}`">{{ row.risk_hint_label }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="description" label="含义说明" min-width="180" show-overflow-tooltip />
        <el-table-column label="自动触发规则 JSON" min-width="200">
          <template #default="{ row }">
            <code class="rule-code">{{ JSON.stringify(row.rule_json || {}) }}</code>
          </template>
        </el-table-column>
        <el-table-column label="启用" width="75">
          <template #default="{ row }">
            <el-switch :model-value="row.is_enabled === 1" @change="(val) => toggleStatus(row, val ? 1 : 0)" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="115" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="primary" link @click="openForm(row)">编辑</el-button>
            <el-button size="small" type="danger" link @click="removeTag(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <el-dialog v-model="dialogVisible" :title="editingId ? '编辑画像标签' : '新增画像标签'" width="580px">
      <el-form :model="form" label-position="top">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="标签编码（英文蛇形）">
              <el-input v-model="form.tag_code" :disabled="Boolean(editingId)" placeholder="如 tag_late_sleep" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="标签中文名称">
              <el-input v-model="form.tag_name" placeholder="如 冲刺期睡眠不足" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="12">
          <el-col :span="8">
            <el-form-item label="标签分类">
              <el-select v-model="form.category" style="width: 100%">
                <el-option label="情绪体验" value="emotion" />
                <el-option label="生理作息" value="sleep" />
                <el-option label="认知归因" value="cognition" />
                <el-option label="考期特征" value="stage" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="权重系数">
              <el-input-number v-model="form.weight" :min="0.1" :max="5" :step="0.1" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="关联风险等级">
              <el-select v-model="form.risk_hint_level" style="width: 100%">
                <el-option label="0 - 正常（绿）" :value="0" />
                <el-option label="1 - 轻度关注（黄）" :value="1" />
                <el-option label="2 - 中度预警（橙）" :value="2" />
                <el-option label="3 - 高危危机（红）" :value="3" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="标签含义说明">
          <el-input v-model="form.description" maxlength="255" />
        </el-form-item>
        <el-form-item label="快捷填充常用触发规则模板">
          <div class="tpl-btns">
            <el-button size="small" plain @click="applyTemplate('overload')">超负荷学时</el-button>
            <el-button size="small" plain @click="applyTemplate('sleep')">失眠不足</el-button>
            <el-button size="small" plain @click="applyTemplate('climb')">连续爬坡</el-button>
            <el-button size="small" plain @click="applyTemplate('mock')">模考滑坡</el-button>
          </div>
        </el-form-item>
        <el-form-item label="触发条件规则 JSON">
          <el-input v-model="ruleJsonText" type="textarea" :rows="3" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitForm">保存标签</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/**
 * 管理端【压力画像标签体系管理】。
 */
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '@/utils/request'

const loading = ref(false)
const saving = ref(false)
const tags = ref([])
const filters = reactive({ keyword: '', category: '' })
const dialogVisible = ref(false)
const editingId = ref(null)
const ruleJsonText = ref('{}')

const form = reactive({
  tag_code: '',
  tag_name: '',
  category: 'emotion',
  description: '',
  weight: 1.0,
  risk_hint_level: 1,
})

const RULE_TEMPLATES = {
  overload: { dim_academic_load_gte: 80, study_hours_gte: 11.5 },
  sleep: { sleep_hours_lte: 5.5, somatic: '失眠' },
  climb: { consecutive_rise_days: 3 },
  mock: { mock_delta_lte: -10 },
}

function applyTemplate(key) {
  ruleJsonText.value = JSON.stringify(RULE_TEMPLATES[key], null, 2)
}

async function fetchTags() {
  loading.value = true
  try {
    const params = {}
    if (filters.keyword) params.keyword = filters.keyword
    if (filters.category) params.category = filters.category
    const data = await request.get('/admin/tags', { params })
    tags.value = data.items || []
  } finally {
    loading.value = false
  }
}

function openForm(row) {
  editingId.value = row ? row.id : null
  if (row) {
    Object.assign(form, {
      tag_code: row.tag_code,
      tag_name: row.tag_name,
      category: row.category,
      description: row.description,
      weight: row.weight,
      risk_hint_level: row.risk_hint_level,
    })
    ruleJsonText.value = JSON.stringify(row.rule_json || {}, null, 2)
  } else {
    Object.assign(form, {
      tag_code: '',
      tag_name: '',
      category: 'emotion',
      description: '',
      weight: 1.0,
      risk_hint_level: 1,
    })
    ruleJsonText.value = '{}'
  }
  dialogVisible.value = true
}

async function submitForm() {
  let parsedRule = {}
  try {
    parsedRule = ruleJsonText.value.trim() ? JSON.parse(ruleJsonText.value) : {}
  } catch {
    ElMessage.error('规则 JSON 格式不正确，请检查语法')
    return
  }
  saving.value = true
  try {
    const payload = { ...form, rule_json: parsedRule }
    if (editingId.value) {
      await request.put(`/admin/tags/${editingId.value}`, payload)
      ElMessage.success('画像标签已更新')
    } else {
      await request.post('/admin/tags', payload)
      ElMessage.success('画像标签已创建')
    }
    dialogVisible.value = false
    await fetchTags()
  } finally {
    saving.value = false
  }
}

async function toggleStatus(row, target) {
  await request.patch(`/admin/tags/${row.id}/status`, { is_enabled: target })
  ElMessage.success(target === 1 ? '标签已启用' : '标签已停用')
  await fetchTags()
}

async function removeTag(row) {
  const ok = await ElMessageBox.confirm(`确认删除标签「${row.tag_name}」吗？`, '确认删除', {
    type: 'warning',
  }).catch(() => false)
  if (!ok) return
  await request.delete(`/admin/tags/${row.id}`)
  ElMessage.success('标签已删除')
  await fetchTags()
}

onMounted(fetchTags)
</script>

<style scoped>
.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.filters {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.rule-code {
  font-size: 12px;
  color: var(--text-secondary);
  background: #f6f1e8;
  border: none;
  padding: 4px 10px;
  border-radius: 999px;
}

.tpl-btns {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
</style>
