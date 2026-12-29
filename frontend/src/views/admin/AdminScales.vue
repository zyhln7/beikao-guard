<template>
  <div v-loading="loading" class="admin-scales">
    <div class="page-card">
      <div class="toolbar">
        <div class="filters">
          <el-input
            v-model="filters.keyword"
            placeholder="搜索量表名称或编码"
            clearable
            style="width: 220px"
            @keyup.enter="fetchScales"
          />
          <el-select v-model="filters.category" clearable placeholder="量表分类" style="width: 140px" @change="fetchScales">
            <el-option label="感知压力" value="stress" />
            <el-option label="焦虑筛查" value="anxiety" />
            <el-option label="抑郁筛查" value="depression" />
          </el-select>
          <el-select v-model="filters.is_enabled" clearable placeholder="状态" style="width: 120px" @change="fetchScales">
            <el-option label="已启用" :value="1" />
            <el-option label="已停用" :value="0" />
          </el-select>
          <el-button plain @click="fetchScales">查询</el-button>
        </div>
        <el-button type="primary" @click="openScaleForm(null)">新增量表</el-button>
      </div>

      <el-table :data="scales" stripe border style="margin-top: 14px">
        <el-table-column prop="scale_code" label="量表编码" width="110" />
        <el-table-column prop="scale_name" label="量表名称" min-width="200" />
        <el-table-column prop="version" label="版本" width="75" />
        <el-table-column prop="category_label" label="分类" width="95" />
        <el-table-column prop="question_count" label="题数" width="65" />
        <el-table-column label="总分区间" width="95">
          <template #default="{ row }">{{ row.min_score }}~{{ row.max_score }}</template>
        </el-table-column>
        <el-table-column prop="record_count" label="历史测评数" width="95" />
        <el-table-column label="启用状态" width="95">
          <template #default="{ row }">
            <el-switch
              :model-value="row.is_enabled === 1"
              @change="(val) => toggleStatus(row, val ? 1 : 0)"
            />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="270" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="primary" link @click="openEditorDrawer(row)">题库与常模</el-button>
            <el-button size="small" link @click="openScaleForm(row)">编辑</el-button>
            <el-button size="small" type="success" link @click="cloneScale(row)">复制新版本</el-button>
            <el-tooltip
              :content="row.can_delete ? '删除该量表' : '已有历史测评记录，禁止删除，请停用或复制新版本'"
              placement="top"
            >
              <span>
                <el-button
                  size="small"
                  type="danger"
                  link
                  :disabled="!row.can_delete"
                  @click="removeScale(row)"
                >
                  删除
                </el-button>
              </span>
            </el-tooltip>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 新增/编辑量表基础信息弹窗 -->
    <el-dialog v-model="scaleFormVisible" :title="editingScaleId ? '编辑量表信息' : '新增心理量表'" width="520px">
      <el-form ref="scaleFormRef" :model="scaleForm" :rules="scaleRules" label-position="top">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="量表编码" prop="scale_code">
              <el-input v-model="scaleForm.scale_code" :disabled="Boolean(editingScaleId)" placeholder="如 PSS-10" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="版本号" prop="version">
              <el-input v-model="scaleForm.version" placeholder="如 1.0" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="量表名称" prop="scale_name">
          <el-input v-model="scaleForm.scale_name" placeholder="请输入量表中文名称" />
        </el-form-item>
        <el-row :gutter="12">
          <el-col :span="8">
            <el-form-item label="量表分类" prop="category">
              <el-select v-model="scaleForm.category" style="width: 100%">
                <el-option label="感知压力" value="stress" />
                <el-option label="焦虑筛查" value="anxiety" />
                <el-option label="抑郁筛查" value="depression" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="预计耗时(分)">
              <el-input-number v-model="scaleForm.estimate_minutes" :min="1" :max="60" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="排序权重">
              <el-input-number v-model="scaleForm.sort_order" :min="0" :max="999" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="简介与指导语">
          <el-input v-model="scaleForm.description" type="textarea" :rows="3" maxlength="500" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="scaleFormVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingScale" @click="submitScaleForm">保存</el-button>
      </template>
    </el-dialog>

    <!-- 题库与常模可视化维护抽屉 -->
    <el-drawer
      v-model="drawerVisible"
      :title="activeScale ? `${activeScale.scale_name}（v${activeScale.version}）- 题库与常模配置` : '量表配置'"
      size="760px"
    >
      <el-alert
        v-if="activeScale && activeScale.record_count > 0"
        type="warning"
        :closable="false"
        show-icon
        style="margin-bottom: 12px"
        :title="`该量表已有 ${activeScale.record_count} 条历史测评记录：禁止删除题目，如需结构调整建议先“复制新版本”。`"
      />

      <el-tabs v-model="drawerTab">
        <el-tab-pane :label="`题目管理（${drawerQuestions.length}）`" name="questions">
          <div style="margin-bottom: 10px; text-align: right">
            <el-button type="primary" size="small" @click="openQuestionForm(null)">新增题目</el-button>
          </div>
          <el-table :data="drawerQuestions" border size="small">
            <el-table-column prop="question_no" label="题号" width="55" />
            <el-table-column prop="content" label="题干内容" min-width="240" />
            <el-table-column prop="dimension_label" label="维度" width="85" />
            <el-table-column label="标记" width="130">
              <template #default="{ row }">
                <el-tag v-if="row.is_reverse === 1" size="small" type="info" style="margin-right: 4px">反向</el-tag>
                <el-tag v-if="row.is_crisis_item === 1" size="small" type="danger">
                  危机≥{{ row.crisis_threshold }}
                </el-tag>
                <span v-if="!row.is_reverse && !row.is_crisis_item" class="muted-text">正向</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="110">
              <template #default="{ row }">
                <el-button size="small" type="primary" link @click="openQuestionForm(row)">编辑</el-button>
                <el-button
                  size="small"
                  type="danger"
                  link
                  :disabled="!activeScale?.can_delete"
                  @click="removeQuestion(row)"
                >
                  删除
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <el-tab-pane :label="`常模解读区间（${drawerNorms.length}）`" name="norms">
          <div style="margin-bottom: 10px; text-align: right">
            <el-button type="primary" size="small" @click="openNormForm(null)">新增常模区间</el-button>
          </div>
          <el-table :data="drawerNorms" border size="small">
            <el-table-column prop="level_name" label="等级名称" width="140" />
            <el-table-column label="分数范围" width="90">
              <template #default="{ row }">{{ row.min_score }}~{{ row.max_score }}</template>
            </el-table-column>
            <el-table-column label="预警分级" width="110">
              <template #default="{ row }">
                <span class="risk-badge" :class="`risk-${row.warning_level}`">{{ row.warning_label }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="interpretation" label="温和解读文案" min-width="200" show-overflow-tooltip />
            <el-table-column label="操作" width="110">
              <template #default="{ row }">
                <el-button size="small" type="primary" link @click="openNormForm(row)">编辑</el-button>
                <el-button size="small" type="danger" link @click="removeNorm(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </el-drawer>

    <!-- 新增/编辑题目弹窗 -->
    <el-dialog v-model="qFormVisible" :title="editingQId ? '编辑量表题目' : '新增量表题目'" width="600px">
      <el-form :model="qForm" label-position="top">
        <el-row :gutter="12">
          <el-col :span="6">
            <el-form-item label="题号">
              <el-input-number v-model="qForm.question_no" :min="1" :max="200" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="映射压力维度">
              <el-select v-model="qForm.dimension" style="width: 100%">
                <el-option label="学业负荷" value="load" />
                <el-option label="时间焦虑" value="time" />
                <el-option label="自我效能" value="efficacy" />
                <el-option label="躯体症状" value="soma" />
                <el-option label="社会支持" value="support" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="5">
            <el-form-item label="反向计分">
              <el-switch v-model="qForm.is_reverse" :active-value="1" :inactive-value="0" />
            </el-form-item>
          </el-col>
          <el-col :span="5">
            <el-form-item label="危机筛查项">
              <el-switch v-model="qForm.is_crisis_item" :active-value="1" :inactive-value="0" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item v-if="qForm.is_crisis_item === 1" label="危机触发阈值（原始分 ≥ 该值一票否决升级红色预警）">
          <el-input-number v-model="qForm.crisis_threshold" :min="0" :max="20" />
        </el-form-item>
        <el-form-item label="题干中文文案">
          <el-input v-model="qForm.content" type="textarea" :rows="2" maxlength="500" />
        </el-form-item>
        <el-form-item label="选项与分值配置">
          <div class="opt-rows">
            <div v-for="(opt, idx) in qForm.options" :key="idx" class="opt-row">
              <el-input v-model="opt.label" placeholder="选项文案" style="flex: 1" />
              <el-input-number v-model="opt.score" :min="0" :max="20" style="width: 110px" />
              <el-button
                type="danger"
                link
                :disabled="qForm.options.length <= 2"
                @click="qForm.options.splice(idx, 1)"
              >
                移除
              </el-button>
            </div>
            <el-button size="small" plain @click="qForm.options.push({ label: '', score: qForm.options.length })">
              + 添加选项
            </el-button>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="qFormVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingQ" @click="submitQuestionForm">保存题目</el-button>
      </template>
    </el-dialog>

    <!-- 新增/编辑常模区间弹窗 -->
    <el-dialog v-model="nFormVisible" :title="editingNId ? '编辑常模解读区间' : '新增常模解读区间'" width="560px">
      <el-form :model="nForm" label-position="top">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="等级名称">
              <el-input v-model="nForm.level_name" placeholder="如 轻度感知压力" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="映射预警分级">
              <el-select v-model="nForm.warning_level" style="width: 100%">
                <el-option label="0 - 正常（绿）" :value="0" />
                <el-option label="1 - 轻度关注（黄）" :value="1" />
                <el-option label="2 - 中度预警（橙）" :value="2" />
                <el-option label="3 - 高危危机（红）" :value="3" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="最低分值（含）">
              <el-input-number v-model="nForm.min_score" :min="0" :max="500" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="最高分值（含）">
              <el-input-number v-model="nForm.max_score" :min="0" :max="500" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="温和客观解读文案">
          <el-input v-model="nForm.interpretation" type="textarea" :rows="2" maxlength="500" />
        </el-form-item>
        <el-form-item label="调适行动建议">
          <el-input v-model="nForm.suggestion" type="textarea" :rows="2" maxlength="500" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="nFormVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingN" @click="submitNormForm">保存区间</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/**
 * 管理端【量表库与测评题库管理】：支持量表 CRUD、版本复制、启停、历史记录保护与题库/常模可视化编辑。
 */
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '@/utils/request'

const loading = ref(false)
const scales = ref([])
const filters = reactive({ keyword: '', category: '', is_enabled: '' })

const scaleFormVisible = ref(false)
const editingScaleId = ref(null)
const savingScale = ref(false)
const scaleFormRef = ref(null)
const scaleForm = reactive({
  scale_code: '',
  scale_name: '',
  version: '1.0',
  category: 'stress',
  description: '',
  estimate_minutes: 3,
  sort_order: 10,
})
const scaleRules = {
  scale_code: [{ required: true, message: '请输入量表编码', trigger: 'blur' }],
  scale_name: [{ required: true, message: '请输入量表名称', trigger: 'blur' }],
  version: [{ required: true, message: '请输入版本号', trigger: 'blur' }],
  category: [{ required: true, message: '请选择分类', trigger: 'change' }],
}

const drawerVisible = ref(false)
const drawerTab = ref('questions')
const activeScale = ref(null)
const drawerQuestions = ref([])
const drawerNorms = ref([])

const qFormVisible = ref(false)
const editingQId = ref(null)
const savingQ = ref(false)
const qForm = reactive({
  question_no: 1,
  content: '',
  dimension: 'load',
  is_reverse: 0,
  is_crisis_item: 0,
  crisis_threshold: 1,
  options: [],
})

const nFormVisible = ref(false)
const editingNId = ref(null)
const savingN = ref(false)
const nForm = reactive({
  level_name: '',
  min_score: 0,
  max_score: 10,
  warning_level: 0,
  interpretation: '',
  suggestion: '',
})

async function fetchScales() {
  loading.value = true
  try {
    const params = {}
    if (filters.keyword) params.keyword = filters.keyword
    if (filters.category) params.category = filters.category
    if (filters.is_enabled === 0 || filters.is_enabled === 1) params.is_enabled = filters.is_enabled
    const data = await request.get('/admin/scales', { params })
    scales.value = data.items || []
  } finally {
    loading.value = false
  }
}

function openScaleForm(row) {
  editingScaleId.value = row ? row.id : null
  if (row) {
    Object.assign(scaleForm, {
      scale_code: row.scale_code,
      scale_name: row.scale_name,
      version: row.version,
      category: row.category,
      description: row.description,
      estimate_minutes: row.estimate_minutes,
      sort_order: row.sort_order,
    })
  } else {
    Object.assign(scaleForm, {
      scale_code: '',
      scale_name: '',
      version: '1.0',
      category: 'stress',
      description: '',
      estimate_minutes: 3,
      sort_order: 10,
    })
  }
  scaleFormVisible.value = true
}

async function submitScaleForm() {
  const valid = await scaleFormRef.value?.validate().catch(() => false)
  if (!valid) return
  savingScale.value = true
  try {
    if (editingScaleId.value) {
      await request.put(`/admin/scales/${editingScaleId.value}`, scaleForm)
      ElMessage.success('量表信息已更新')
    } else {
      await request.post('/admin/scales', scaleForm)
      ElMessage.success('量表创建成功')
    }
    scaleFormVisible.value = false
    await fetchScales()
  } finally {
    savingScale.value = false
  }
}

async function toggleStatus(row, target) {
  await request.patch(`/admin/scales/${row.id}/status`, { is_enabled: target })
  ElMessage.success(target === 1 ? '量表已启用' : '量表已停用')
  await fetchScales()
}

async function cloneScale(row) {
  const ok = await ElMessageBox.confirm(
    `将深拷贝「${row.scale_name} v${row.version}」的全部题目与常模生成新版本草稿，是否继续？`,
    '复制新版本',
    { type: 'info' },
  ).catch(() => false)
  if (!ok) return
  const created = await request.post(`/admin/scales/${row.id}/clone`, {})
  ElMessage.success(`已复制生成草稿版本 v${created.version}`)
  await fetchScales()
}

async function removeScale(row) {
  const ok = await ElMessageBox.confirm(`确认删除量表「${row.scale_name} v${row.version}」吗？`, '确认删除', {
    type: 'warning',
  }).catch(() => false)
  if (!ok) return
  await request.delete(`/admin/scales/${row.id}`)
  ElMessage.success('量表已删除')
  await fetchScales()
}

async function openEditorDrawer(row) {
  drawerVisible.value = true
  await reloadScaleDetail(row.id)
}

async function reloadScaleDetail(scaleId) {
  const data = await request.get(`/admin/scales/${scaleId}`)
  activeScale.value = data.scale
  drawerQuestions.value = data.questions || []
  drawerNorms.value = data.norms || []
}

function openQuestionForm(row) {
  editingQId.value = row ? row.id : null
  if (row) {
    Object.assign(qForm, {
      question_no: row.question_no,
      content: row.content,
      dimension: row.dimension,
      is_reverse: row.is_reverse,
      is_crisis_item: row.is_crisis_item,
      crisis_threshold: row.crisis_threshold ?? 1,
      options: (row.options || []).map((o) => ({ label: o.label, score: o.score })),
    })
  } else {
    const nextNo = drawerQuestions.value.length
      ? Math.max(...drawerQuestions.value.map((q) => q.question_no)) + 1
      : 1
    Object.assign(qForm, {
      question_no: nextNo,
      content: '',
      dimension: 'load',
      is_reverse: 0,
      is_crisis_item: 0,
      crisis_threshold: 1,
      options: [
        { label: '完全不会', score: 0 },
        { label: '好几天', score: 1 },
        { label: '超过一半的天数', score: 2 },
        { label: '几乎每天', score: 3 },
      ],
    })
  }
  qFormVisible.value = true
}

async function submitQuestionForm() {
  if (!qForm.content.trim()) {
    ElMessage.warning('请填写题干内容')
    return
  }
  if (qForm.options.some((o) => !o.label.trim())) {
    ElMessage.warning('请确保所有选项文案均已填写')
    return
  }
  savingQ.value = true
  try {
    const payload = { ...qForm, options: qForm.options.map((o) => ({ label: o.label.trim(), score: o.score })) }
    if (editingQId.value) {
      await request.put(`/admin/questions/${editingQId.value}`, payload)
      ElMessage.success('题目配置已保存')
    } else {
      await request.post(`/admin/scales/${activeScale.value.id}/questions`, payload)
      ElMessage.success('题目已添加')
    }
    qFormVisible.value = false
    await reloadScaleDetail(activeScale.value.id)
    await fetchScales()
  } finally {
    savingQ.value = false
  }
}

async function removeQuestion(row) {
  const ok = await ElMessageBox.confirm(`确认删除第 ${row.question_no} 题吗？`, '确认删除', {
    type: 'warning',
  }).catch(() => false)
  if (!ok) return
  await request.delete(`/admin/questions/${row.id}`)
  ElMessage.success('题目已删除')
  await reloadScaleDetail(activeScale.value.id)
  await fetchScales()
}

function openNormForm(row) {
  editingNId.value = row ? row.id : null
  if (row) {
    Object.assign(nForm, {
      level_name: row.level_name,
      min_score: row.min_score,
      max_score: row.max_score,
      warning_level: row.warning_level,
      interpretation: row.interpretation,
      suggestion: row.suggestion,
    })
  } else {
    Object.assign(nForm, {
      level_name: '',
      min_score: 0,
      max_score: 10,
      warning_level: 0,
      interpretation: '',
      suggestion: '',
    })
  }
  nFormVisible.value = true
}

async function submitNormForm() {
  if (!nForm.level_name.trim() || !nForm.interpretation.trim() || !nForm.suggestion.trim()) {
    ElMessage.warning('请完整填写等级名称、解读文案与建议')
    return
  }
  savingN.value = true
  try {
    if (editingNId.value) {
      await request.put(`/admin/norms/${editingNId.value}`, nForm)
      ElMessage.success('常模区间已保存')
    } else {
      await request.post(`/admin/scales/${activeScale.value.id}/norms`, nForm)
      ElMessage.success('常模区间已添加')
    }
    nFormVisible.value = false
    await reloadScaleDetail(activeScale.value.id)
  } finally {
    savingN.value = false
  }
}

async function removeNorm(row) {
  const ok = await ElMessageBox.confirm(`确认删除区间「${row.level_name}」吗？`, '确认删除', {
    type: 'warning',
  }).catch(() => false)
  if (!ok) return
  await request.delete(`/admin/norms/${row.id}`)
  ElMessage.success('常模区间已删除')
  await reloadScaleDetail(activeScale.value.id)
}

onMounted(fetchScales)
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

.opt-rows {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: 100%;
}

.opt-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
</style>
