<template>
  <div v-loading="loading" class="study-grid">
    <!-- 顶部 4 张汇总 KPI -->
    <div class="kpi-row">
      <div class="page-card">
        <div class="muted-text">近14天平均有效学习</div>
        <div class="kpi-val">{{ summary.avg_study_hours }} <span>小时/天</span></div>
      </div>
      <div class="page-card">
        <div class="muted-text">近14天平均睡眠</div>
        <div class="kpi-val">{{ summary.avg_sleep_hours }} <span>小时/天</span></div>
      </div>
      <div class="page-card">
        <div class="muted-text">平均作息规律度</div>
        <div class="kpi-val">{{ summary.avg_regularity }} <span>分</span></div>
      </div>
      <div class="page-card">
        <div class="muted-text">最近一次模考</div>
        <div v-if="summary.latest_mock" class="kpi-val" style="font-size: 20px">
          {{ summary.latest_mock.mock_subject }} {{ summary.latest_mock.mock_score }}
          <span
            v-if="summary.latest_mock.mock_delta !== null"
            :style="{ color: summary.latest_mock.mock_delta >= 0 ? '#5D8A7B' : '#C0392B' }"
          >
            ({{ summary.latest_mock.mock_delta >= 0 ? '+' : '' }}{{ summary.latest_mock.mock_delta }})
          </span>
        </div>
        <div v-else class="kpi-val" style="font-size: 16px; color: #8E857B">暂无模考记录</div>
      </div>
    </div>

    <!-- ECharts 学习与睡眠趋势图 -->
    <div class="page-card">
      <div class="card-head">
        <h2 class="section-title" style="margin: 0">近 14 天学习时长与睡眠时长对比</h2>
        <div class="action-btns">
          <el-button type="primary" @click="openCreateDialog">手动录入记录</el-button>
          <el-button plain @click="downloadTemplate">下载 CSV 模板</el-button>
          <el-button type="success" plain @click="importDialogVisible = true">批量导入 CSV</el-button>
        </div>
      </div>
      <div v-if="trend14d.length" ref="chartRef" class="chart-box"></div>
      <el-empty v-else description="暂无作息数据，可手动录入或下载模板批量导入" />
    </div>

    <!-- 历史作息与模考数据表格 -->
    <div class="page-card">
      <h2 class="section-title">备考作息与模考记录明细</h2>
      <el-table :data="items" stripe>
        <el-table-column prop="log_date" label="日期" width="115" />
        <el-table-column prop="study_hours" label="有效学习(h)" width="105" />
        <el-table-column prop="sleep_hours" label="睡眠时长(h)" width="105" />
        <el-table-column label="就寝 / 起床" width="130">
          <template #default="{ row }">
            {{ row.bed_time || '-' }} / {{ row.wake_time || '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="regularity_score" label="规律度" width="80" />
        <el-table-column label="模考成绩与波动" min-width="150">
          <template #default="{ row }">
            <template v-if="row.mock_subject">
              {{ row.mock_subject }}：<strong>{{ row.mock_score ?? '-' }}</strong>
              <span
                v-if="row.mock_delta !== null"
                :style="{ color: row.mock_delta >= 0 ? '#5D8A7B' : '#C0392B', marginLeft: '4px' }"
              >
                ({{ row.mock_delta >= 0 ? '+' : '' }}{{ row.mock_delta }})
              </span>
            </template>
            <span v-else class="muted-text">-</span>
          </template>
        </el-table-column>
        <el-table-column label="来源" width="90">
          <template #default="{ row }">
            <el-tag size="small" :type="row.data_source === 'import' ? 'success' : 'info'">
              {{ row.data_source_label }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="115" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="primary" link @click="openEditDialog(row)">编辑</el-button>
            <el-button size="small" type="danger" link @click="removeItem(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pager-row">
        <el-pagination
          v-model:current-page="page"
          :page-size="10"
          :total="total"
          layout="total, prev, pager, next"
          @current-change="fetchLogs"
        />
      </div>
    </div>

    <!-- 手动录入/编辑弹窗 -->
    <el-dialog
      v-model="formVisible"
      :title="editingId ? '编辑备考作息记录' : '手动录入备考作息与模考数据'"
      width="560px"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <el-row :gutter="14">
          <el-col :span="8">
            <el-form-item label="日期（必填）" prop="log_date">
              <el-date-picker
                v-model="form.log_date"
                type="date"
                value-format="YYYY-MM-DD"
                :disabled="Boolean(editingId)"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="学习时长/h（必填）" prop="study_hours">
              <el-input-number v-model="form.study_hours" :min="0" :max="24" :step="0.5" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="睡眠时长/h（必填）" prop="sleep_hours">
              <el-input-number v-model="form.sleep_hours" :min="0" :max="24" :step="0.5" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-row :gutter="14">
          <el-col :span="8">
            <el-form-item label="就寝时间（选填）">
              <el-input v-model="form.bed_time" placeholder="如 23:30" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="起床时间（选填）">
              <el-input v-model="form.wake_time" placeholder="如 06:30" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="规律度0-100（留空自动算）">
              <el-input-number v-model="form.regularity_score" :min="0" :max="100" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-divider content-position="left">模考成绩波动（选填）</el-divider>
        <el-row :gutter="14">
          <el-col :span="8">
            <el-form-item label="模考科目">
              <el-input v-model="form.mock_subject" placeholder="如 行测 / 数学二" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="模考得分">
              <el-input-number v-model="form.mock_score" :min="0" :max="500" :step="0.5" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="较上次波动（留空自动算）">
              <el-input-number v-model="form.mock_delta" :min="-300" :max="300" :step="0.5" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitForm">保存记录</el-button>
      </template>
    </el-dialog>

    <!-- CSV 批量导入弹窗 -->
    <el-dialog v-model="importDialogVisible" title="批量导入作息与学习 CSV 数据" width="580px">
      <p class="muted-text" style="margin-top: 0">
        支持 UTF-8 / GBK 编码的 <code>.csv</code> 文件（Excel 可直接另存为 CSV）。必填列为：日期、有效学习时长、睡眠时长。
      </p>
      <el-upload
        drag
        action=""
        accept=".csv"
        :auto-upload="false"
        :limit="1"
        :on-change="handleFileSelect"
        :on-remove="() => (selectedFile = null)"
      >
        <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
        <div class="el-upload__text">将 .csv 文件拖到此处，或<em>点击选择文件</em></div>
      </el-upload>

      <div v-if="importResult" class="import-summary">
        <el-alert
          :type="importResult.failed_count > 0 ? 'warning' : 'success'"
          :closable="false"
          show-icon
          :title="`共读取 ${importResult.total_rows} 行：成功 ${importResult.success_count} 条，失败 ${importResult.failed_count} 条`"
        />
        <el-table
          v-if="importResult.errors?.length"
          :data="importResult.errors"
          size="small"
          border
          max-height="180"
          style="margin-top: 10px"
        >
          <el-table-column prop="row" label="行号" width="70" />
          <el-table-column prop="reason" label="校验失败原因" />
        </el-table>
      </div>

      <template #footer>
        <el-button @click="importDialogVisible = false">关闭</el-button>
        <el-button type="primary" :loading="importing" :disabled="!selectedFile" @click="submitCsvImport">
          开始导入
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/**
 * 考生端【备考作息与学习数据接入】：支持表单录入、CSV 模板下载与批量逐行校验导入。
 */
import { nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import * as echarts from 'echarts'
import { ElMessage, ElMessageBox } from 'element-plus'
import request, { IS_STANDALONE_MODE, getStoredToken } from '@/utils/request'
import { GLASS_COLORS, glassTooltip, glassXAxis, glassYAxis } from '@/utils/chartTheme'

const todayStr = () => {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

const loading = ref(false)
const saving = ref(false)
const importing = ref(false)
const items = ref([])
const total = ref(0)
const page = ref(1)
const trend14d = ref([])
const summary = reactive({
  avg_study_hours: 0,
  avg_sleep_hours: 0,
  avg_regularity: 0,
  latest_mock: null,
})

const formVisible = ref(false)
const editingId = ref(null)
const formRef = ref(null)
const form = reactive({
  log_date: todayStr(),
  study_hours: 8,
  sleep_hours: 7,
  bed_time: '',
  wake_time: '',
  regularity_score: null,
  mock_subject: '',
  mock_score: null,
  mock_delta: null,
})

const rules = {
  log_date: [{ required: true, message: '请选择日期', trigger: 'change' }],
  study_hours: [{ required: true, message: '请填写有效学习时长', trigger: 'blur' }],
  sleep_hours: [{ required: true, message: '请填写睡眠时长', trigger: 'blur' }],
}

const importDialogVisible = ref(false)
const selectedFile = ref(null)
const importResult = ref(null)

const chartRef = ref(null)
let chartInstance = null

function renderChart() {
  if (!trend14d.value.length || !chartRef.value) return
  chartInstance = chartInstance || echarts.init(chartRef.value)
  chartInstance.setOption({
    backgroundColor: 'transparent',
    tooltip: glassTooltip('axis'),
    legend: { data: ['有效学习时长(h)', '睡眠时长(h)', '规律度'], bottom: 0, textStyle: { color: GLASS_COLORS.axisText } },
    grid: { top: 24, left: 42, right: 44, bottom: 44 },
    xAxis: glassXAxis(trend14d.value.map((i) => i.date.slice(5))),
    yAxis: [
      glassYAxis({ name: '小时', min: 0, max: 16 }),
      glassYAxis({ name: '规律度', min: 0, max: 100, splitLine: { show: false } }),
    ],
    series: [
      {
        name: '有效学习时长(h)',
        type: 'bar',
        barMaxWidth: 22,
        data: trend14d.value.map((i) => i.study_hours),
        itemStyle: { color: GLASS_COLORS.teal, borderRadius: [8, 8, 0, 0] },
      },
      {
        name: '睡眠时长(h)',
        type: 'bar',
        barMaxWidth: 22,
        data: trend14d.value.map((i) => i.sleep_hours),
        itemStyle: { color: GLASS_COLORS.sky, borderRadius: [8, 8, 0, 0] },
      },
      {
        name: '规律度',
        type: 'line',
        yAxisIndex: 1,
        smooth: true,
        symbolSize: 7,
        data: trend14d.value.map((i) => i.regularity_score),
        lineStyle: { color: GLASS_COLORS.coral, width: 2.2 },
        itemStyle: { color: GLASS_COLORS.coral },
      },
    ],
  })
}

async function fetchLogs(targetPage = 1) {
  loading.value = true
  page.value = targetPage
  try {
    const data = await request.get('/student/study-logs', { params: { page: targetPage, page_size: 10 } })
    items.value = data.items || []
    total.value = data.total || 0
    trend14d.value = data.trend_14d || []
    Object.assign(summary, data.summary || {})
    await nextTick()
    renderChart()
  } finally {
    loading.value = false
  }
}

function openCreateDialog() {
  editingId.value = null
  Object.assign(form, {
    log_date: todayStr(),
    study_hours: 8,
    sleep_hours: 7,
    bed_time: '',
    wake_time: '',
    regularity_score: null,
    mock_subject: '',
    mock_score: null,
    mock_delta: null,
  })
  formVisible.value = true
}

function openEditDialog(row) {
  editingId.value = row.id
  Object.assign(form, {
    log_date: row.log_date,
    study_hours: row.study_hours,
    sleep_hours: row.sleep_hours,
    bed_time: row.bed_time || '',
    wake_time: row.wake_time || '',
    regularity_score: row.regularity_score,
    mock_subject: row.mock_subject || '',
    mock_score: row.mock_score,
    mock_delta: row.mock_delta,
  })
  formVisible.value = true
}

async function submitForm() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return
  saving.value = true
  try {
    const payload = {
      log_date: form.log_date,
      study_hours: form.study_hours,
      sleep_hours: form.sleep_hours,
      bed_time: form.bed_time?.trim() || null,
      wake_time: form.wake_time?.trim() || null,
      regularity_score: form.regularity_score,
      mock_subject: form.mock_subject?.trim() || null,
      mock_score: form.mock_score,
      mock_delta: form.mock_delta,
    }
    if (editingId.value) {
      await request.put(`/student/study-logs/${editingId.value}`, payload)
      ElMessage.success('作息记录已更新')
    } else {
      await request.post('/student/study-logs', payload)
      ElMessage.success('作息与学习数据已保存')
    }
    formVisible.value = false
    await fetchLogs(1)
  } finally {
    saving.value = false
  }
}

async function removeItem(row) {
  const ok = await ElMessageBox.confirm(`确认删除 ${row.log_date} 的作息记录吗？`, '确认删除', {
    type: 'warning',
  }).catch(() => false)
  if (!ok) return
  await request.delete(`/student/study-logs/${row.id}`)
  ElMessage.success('记录已删除')
  await fetchLogs(page.value)
}

async function downloadTemplate() {
  let blob
  if (IS_STANDALONE_MODE) {
    const { buildStudyLogCsvTemplate } = await import('@/utils/standaloneMock')
    blob = new Blob([`\uFEFF${buildStudyLogCsvTemplate()}`], { type: 'text/csv;charset=utf-8;' })
  } else {
    const resp = await fetch('/api/v1/student/study-logs/template', {
      headers: { Authorization: `Bearer ${getStoredToken()}` },
    })
    if (!resp.ok) {
      ElMessage.error('模板下载失败，请检查后端服务状态')
      return
    }
    blob = await resp.blob()
  }
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = '备考作息与模考数据导入模板.csv'
  link.click()
  URL.revokeObjectURL(url)
}

function handleFileSelect(uploadFile) {
  selectedFile.value = uploadFile.raw
  importResult.value = null
}

async function submitCsvImport() {
  if (!selectedFile.value) return
  importing.value = true
  try {
    const fd = new FormData()
    fd.append('file', selectedFile.value)
    const data = await request.post('/student/study-logs/import-csv', fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    importResult.value = data
    ElMessage.success(`导入完成：成功 ${data.success_count} 条，失败 ${data.failed_count} 条`)
    await fetchLogs(1)
  } finally {
    importing.value = false
  }
}

function handleResize() {
  chartInstance?.resize()
}

onMounted(() => {
  fetchLogs(1)
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  chartInstance?.dispose()
})
</script>

<style scoped>
.study-grid {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.kpi-row {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 18px;
}

.kpi-val {
  font-size: 28px;
  font-weight: 600;
  letter-spacing: 0.01em;
  color: var(--warm-sage-deep);
  margin-top: 8px;
  font-variant-numeric: tabular-nums;
}

.kpi-val span {
  font-size: 13px;
  font-weight: 400;
  color: var(--text-secondary);
}

.card-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.action-btns {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.chart-box {
  width: 100%;
  height: 270px;
  margin-top: 12px;
}

.pager-row {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
}

.import-summary {
  margin-top: 14px;
}

@media (max-width: 960px) {
  .kpi-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 600px) {
  .kpi-row {
    grid-template-columns: 1fr;
  }
}
</style>
