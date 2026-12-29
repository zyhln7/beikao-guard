<template>
  <div v-loading="loading" class="assessment-wrap">
    <!-- 未进入作答态：展示量表选择与历史记录 -->
    <template v-if="!takingScale">
      <el-tabs v-model="activeTab">
        <el-tab-pane label="在线量表测评" name="scales">
          <div class="scale-grid">
            <div v-for="scale in scales" :key="scale.id" class="page-card scale-card">
              <div class="scale-top">
                <el-tag size="small" effect="light">{{ scale.category_label }}</el-tag>
                <span class="muted-text">v{{ scale.version }} · 约 {{ scale.estimate_minutes }} 分钟</span>
              </div>
              <h3 class="scale-title">{{ scale.scale_name }}</h3>
              <p class="muted-text scale-desc">{{ scale.description }}</p>
              <div class="scale-meta">
                <span>共 <strong>{{ scale.question_count }}</strong> 题</span>
                <span>分值范围 {{ scale.min_score }}~{{ scale.max_score }}</span>
              </div>

              <div v-if="scale.last_record" class="last-result">
                <span>最近：{{ scale.last_record.total_score }} 分</span>
                <span class="risk-badge" :class="`risk-${scale.last_record.warning_level}`">
                  {{ gentleWarningShort(scale.last_record.warning_level, scale.last_record.level_name) }}
                </span>
              </div>
              <div v-else class="last-result muted-text">尚未完成过此量表测评</div>

              <div class="scale-actions">
                <el-button type="primary" @click="startScale(scale.id)">
                  {{ hasDraft(scale.id) ? '继续上次草稿' : '开始测评' }}
                </el-button>
                <el-button
                  v-if="scale.last_record"
                  plain
                  @click="openReport(scale.last_record)"
                >
                  查看上次报告
                </el-button>
              </div>
            </div>
          </div>
          <el-empty v-if="!scales.length && !loading" description="当前暂无已启用的心理量表" />
        </el-tab-pane>

        <el-tab-pane label="我的测评历史" name="history">
          <div class="page-card">
            <el-table :data="historyItems" stripe>
              <el-table-column prop="scale_name" label="量表名称" min-width="200" />
              <el-table-column prop="total_score" label="总分" width="80" />
              <el-table-column label="近期状态" min-width="150">
                <template #default="{ row }">
                  <span class="risk-badge" :class="`risk-${row.warning_level}`">
                    {{ gentleWarningShort(row.warning_level, row.level_name) }}
                  </span>
                </template>
              </el-table-column>
              <el-table-column label="提交时间" width="180">
                <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
              </el-table-column>
              <el-table-column label="操作" width="175">
                <template #default="{ row }">
                  <el-button size="small" type="primary" link @click="openReport(row)">摘要</el-button>
                  <el-button size="small" type="success" link @click="goFullReport(row.id)">完整报告</el-button>
                </template>
              </el-table-column>
            </el-table>
            <div class="pager-row">
              <el-pagination
                v-model:current-page="historyPage"
                :page-size="10"
                :total="historyTotal"
                layout="total, prev, pager, next"
                @current-change="fetchHistory"
              />
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
    </template>

    <!-- 作答态：默认分步卡片式（一题一屏+进度条+自动暂存），可一键切换整页平铺 -->
    <template v-else>
      <div class="page-card taking-header">
        <div>
          <el-button text @click="exitTaking(false)">← 返回量表列表</el-button>
          <h2 class="section-title" style="margin: 8px 0 4px">{{ takingScale.scale_name }}</h2>
          <p class="muted-text" style="margin: 0">{{ takingScale.description }}</p>
        </div>
        <div class="mode-switch">
          <el-button
            size="small"
            plain
            @click="viewMode = viewMode === 'step' ? 'all' : 'step'"
          >
            {{ viewMode === 'step' ? '切换为整页平铺' : '切换为分步作答' }}
          </el-button>
          <el-button size="small" type="info" text @click="clearCurrentDraft">清空重填</el-button>
        </div>
      </div>

      <div class="page-card progress-card">
        <div class="progress-text">
          <span>作答进度：已完成 <strong>{{ answeredCount }}</strong> / {{ takingQuestions.length }} 题（全部必答）</span>
          <span class="muted-text">已自动暂存草稿</span>
        </div>
        <el-progress :percentage="progressPercent" :stroke-width="10" color="#6B9080" />
      </div>

      <!-- 模式 A：分步卡片式作答（一题一屏） -->
      <div v-if="viewMode === 'step' && currentQuestion" class="page-card step-card">
        <div class="step-index">第 {{ currentQuestion.question_no }} 题 / 共 {{ takingQuestions.length }} 题</div>
        <h3 class="question-title">{{ currentQuestion.content }}</h3>

        <div class="option-list">
          <button
            v-for="opt in currentQuestion.options"
            :key="opt.score"
            type="button"
            class="option-btn"
            :class="{ selected: answers[String(currentQuestion.question_no)] === opt.score }"
            @click="selectOption(currentQuestion.question_no, opt.score, true)"
          >
            <span class="option-label">{{ opt.label }}</span>
            <span class="option-score">{{ opt.score }} 分</span>
          </button>
        </div>

        <div class="step-footer">
          <el-button :disabled="stepIndex === 0" @click="stepIndex--">上一题</el-button>
          <el-button
            v-if="stepIndex < takingQuestions.length - 1"
            type="primary"
            plain
            @click="stepIndex++"
          >
            下一题
          </el-button>
          <el-button v-else type="primary" :loading="submitting" @click="submitScale">
            提交并生成报告
          </el-button>
        </div>

        <!-- 题号快速跳转点 -->
        <div class="dot-nav">
          <button
            v-for="(q, idx) in takingQuestions"
            :key="q.question_no"
            type="button"
            class="dot-num"
            :class="{
              answered: answers[String(q.question_no)] !== undefined,
              current: idx === stepIndex,
              unanswered: highlightMissing && answers[String(q.question_no)] === undefined,
            }"
            @click="stepIndex = idx"
          >
            {{ q.question_no }}
          </button>
        </div>
      </div>

      <!-- 模式 B：整页平铺模式 -->
      <div v-else class="all-questions">
        <div
          v-for="q in takingQuestions"
          :key="q.question_no"
          class="page-card flat-item"
          :class="{ missing: highlightMissing && answers[String(q.question_no)] === undefined }"
        >
          <div class="flat-q-title">
            <span class="q-badge">{{ q.question_no }}</span>
            <span>{{ q.content }}</span>
          </div>
          <el-radio-group
            :model-value="answers[String(q.question_no)]"
            class="flat-radios"
            @change="(val) => selectOption(q.question_no, val, false)"
          >
            <el-radio v-for="opt in q.options" :key="opt.score" :value="opt.score" border>
              {{ opt.label }}（{{ opt.score }}分）
            </el-radio>
          </el-radio-group>
        </div>

        <div class="flat-submit">
          <el-button type="primary" size="large" :loading="submitting" @click="submitScale">
            提交全部作答并生成解读报告
          </el-button>
        </div>
      </div>
    </template>

    <!-- 测评报告解读弹窗 -->
    <el-dialog v-model="reportVisible" title="测评解读报告与调适建议" width="600px">
      <template v-if="activeReport">
        <div class="report-hero">
          <div class="report-score">{{ activeReport.total_score }} <span>分</span></div>
          <div>
            <div style="font-size: 16px; font-weight: 600">{{ activeReport.scale_name }}</div>
            <span class="risk-badge" :class="`risk-${activeReport.warning_level}`" style="margin-top: 8px">
              {{ gentleWarningText(activeReport.warning_level, activeReport.level_name) }}
            </span>
          </div>
        </div>

        <el-alert
          v-if="activeReport.warning_level >= 3 || activeReport.crisis_triggered"
          type="error"
          :closable="false"
          show-icon
          style="margin-bottom: 14px"
          title="高风险支持提示"
          :description="activeReport.hotline_tip || '请立即联系学校心理咨询师或拨打 24 小时免费心理援助热线：12356 / 400-161-9995。'"
        />

        <div class="report-block">
          <div class="block-label">结果解读</div>
          <p class="block-text">{{ activeReport.report_summary }}</p>
        </div>

        <div class="report-block">
          <div class="block-label">个性化调适建议</div>
          <p class="block-text">{{ activeReport.advice_text }}</p>
        </div>

        <div v-if="activeReport.ticket_no" class="report-block soft-notice">
          系统已生成心理支持跟进工单（编号：<strong>{{ activeReport.ticket_no }}</strong>），咨询师将按流程跟进联系。
        </div>

        <div class="muted-text" style="margin-top: 12px">
          免责声明：本报告仅用于备考阶段心理状态自我觉察与支持性疏导，不能替代正规医疗机构诊断。
        </div>
      </template>
      <template #footer>
        <el-button v-if="activeReport?.id" plain @click="goFullReport(activeReport.id)">打开完整报告页 / 导出 PDF</el-button>
        <el-button type="primary" @click="reportVisible = false">我知道了</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/**
 * 考生端【心理量表测评与报告解读】：支持分步卡片/整页平铺切换、草稿自动暂存、必答校验与即时报告。
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '@/utils/request'
import { gentleWarningShort, gentleWarningText } from '@/utils/chartTheme'

const router = useRouter()

const loading = ref(false)
const submitting = ref(false)
const activeTab = ref('scales')

const scales = ref([])
const historyItems = ref([])
const historyPage = ref(1)
const historyTotal = ref(0)

const takingScale = ref(null)
const takingQuestions = ref([])
const answers = reactive({})
const viewMode = ref('step')
const stepIndex = ref(0)
const highlightMissing = ref(false)
const startedAt = ref(0)

const reportVisible = ref(false)
const activeReport = ref(null)

const draftKey = (scaleId) => `esg_scale_draft_${scaleId}`

function hasDraft(scaleId) {
  try {
    const raw = localStorage.getItem(draftKey(scaleId))
    if (!raw) return false
    return Object.keys(JSON.parse(raw)).length > 0
  } catch {
    return false
  }
}

const currentQuestion = computed(() => takingQuestions.value[stepIndex.value] || null)
const answeredCount = computed(
  () => takingQuestions.value.filter((q) => answers[String(q.question_no)] !== undefined).length,
)
const progressPercent = computed(() =>
  takingQuestions.value.length ? Math.round((answeredCount.value / takingQuestions.value.length) * 100) : 0,
)

function persistDraft() {
  if (!takingScale.value) return
  localStorage.setItem(draftKey(takingScale.value.id), JSON.stringify({ ...answers }))
}

function clearAnswers() {
  for (const key of Object.keys(answers)) {
    delete answers[key]
  }
}

async function fetchScales() {
  loading.value = true
  try {
    const data = await request.get('/student/scales')
    scales.value = data.items || []
  } finally {
    loading.value = false
  }
}

async function fetchHistory(page = 1) {
  historyPage.value = page
  const data = await request.get('/student/assessments', { params: { page, page_size: 10 } })
  historyItems.value = data.items || []
  historyTotal.value = data.total || 0
}

async function startScale(scaleId) {
  loading.value = true
  try {
    const data = await request.get(`/student/scales/${scaleId}`)
    takingScale.value = data.scale
    takingQuestions.value = data.questions || []
    clearAnswers()
    highlightMissing.value = false
    startedAt.value = Date.now()

    // 恢复本地草稿并定位至第一道未答题
    try {
      const saved = JSON.parse(localStorage.getItem(draftKey(scaleId)) || '{}')
      Object.assign(answers, saved)
    } catch {
      // 忽略损坏草稿
    }
    const firstUnanswered = takingQuestions.value.findIndex(
      (q) => answers[String(q.question_no)] === undefined,
    )
    stepIndex.value = firstUnanswered >= 0 ? firstUnanswered : 0
  } finally {
    loading.value = false
  }
}

function selectOption(questionNo, score, autoAdvance) {
  answers[String(questionNo)] = score
  persistDraft()
  if (autoAdvance && viewMode.value === 'step' && stepIndex.value < takingQuestions.value.length - 1) {
    setTimeout(() => {
      if (stepIndex.value < takingQuestions.value.length - 1) stepIndex.value += 1
    }, 160)
  }
}

async function clearCurrentDraft() {
  if (!takingScale.value) return
  const ok = await ElMessageBox.confirm('确定清空当前草稿并从第 1 题重新作答吗？', '确认清空', {
    type: 'warning',
  }).catch(() => false)
  if (!ok) return
  clearAnswers()
  localStorage.removeItem(draftKey(takingScale.value.id))
  stepIndex.value = 0
  highlightMissing.value = false
}

async function submitScale() {
  const missingIdx = takingQuestions.value.findIndex(
    (q) => answers[String(q.question_no)] === undefined,
  )
  if (missingIdx >= 0) {
    highlightMissing.value = true
    const missingNo = takingQuestions.value[missingIdx].question_no
    ElMessage.warning(`请先完成全部题目，当前第 ${missingNo} 题尚未作答`)
    if (viewMode.value === 'step') stepIndex.value = missingIdx
    return
  }

  submitting.value = true
  try {
    const durationSeconds = Math.max(1, Math.round((Date.now() - startedAt.value) / 1000))
    const report = await request.post(`/student/scales/${takingScale.value.id}/submit`, {
      answers: { ...answers },
      duration_seconds: durationSeconds,
    })
    localStorage.removeItem(draftKey(takingScale.value.id))
    activeReport.value = report
    reportVisible.value = true
    exitTaking(true)
    await Promise.all([fetchScales(), fetchHistory(1)])
  } finally {
    submitting.value = false
  }
}

function exitTaking(clearState) {
  takingScale.value = null
  takingQuestions.value = []
  if (clearState) clearAnswers()
  highlightMissing.value = false
}

function openReport(row) {
  activeReport.value = row
  reportVisible.value = true
}

function goFullReport(id) {
  reportVisible.value = false
  router.push(`/student/assessments/${id}/report`)
}

function formatTime(val) {
  if (!val) return '-'
  return String(val).replace('T', ' ').slice(0, 19)
}

onMounted(() => {
  fetchScales()
  fetchHistory(1)
})
</script>

<style scoped>
.scale-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
}

.scale-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.scale-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.scale-title {
  margin: 0;
  font-size: 16px;
}

.scale-desc {
  margin: 0;
  min-height: 42px;
}

.scale-meta {
  display: flex;
  justify-content: space-between;
  font-size: 13px;
  color: var(--text-secondary);
}

.last-result {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  border-radius: 18px;
  background: #f7f3ec;
  font-size: 13.5px;
}

.scale-actions {
  display: flex;
  gap: 8px;
  margin-top: auto;
}

.taking-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  flex-wrap: wrap;
  margin-bottom: 14px;
}

.mode-switch {
  display: flex;
  gap: 8px;
  align-items: center;
}

.progress-card {
  margin-bottom: 14px;
}

.progress-text {
  display: flex;
  justify-content: space-between;
  font-size: 13px;
  margin-bottom: 8px;
}

.step-card {
  max-width: 760px;
  margin: 0 auto;
  padding: 34px 36px;
}

.step-index {
  font-size: 13px;
  color: var(--warm-sage-deep);
  font-weight: 500;
}

.question-title {
  margin: 14px 0 26px;
  font-size: 20px;
  font-weight: 500;
  line-height: 1.7;
  color: var(--text-main);
}

.option-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.option-btn {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 17px 24px;
  border-radius: 20px;
  border: none;
  background: #f8f4ec;
  font-size: 15px;
  color: var(--text-main);
  cursor: pointer;
  transition: all 0.22s ease;
  font-family: inherit;
}

.option-btn:hover {
  background: #f1ebe0;
  transform: translateY(-1px);
}

.option-btn:active {
  transform: scale(0.985);
}

.option-btn.selected {
  background: rgba(107, 144, 128, 0.16);
  color: var(--warm-sage-deep);
  font-weight: 600;
  box-shadow: 0 4px 14px rgba(107, 144, 128, 0.12);
}

.option-score {
  font-size: 12px;
  color: var(--text-secondary);
}

.step-footer {
  display: flex;
  justify-content: space-between;
  margin-top: 24px;
}

.dot-nav {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px dashed var(--border-soft);
}

.dot-num {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  border: none;
  background: #f5efe6;
  color: var(--text-body);
  font-size: 12px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.dot-num.answered {
  background: rgba(107, 144, 128, 0.18);
  color: var(--warm-sage-deep);
  font-weight: 600;
}

.dot-num.current {
  background: var(--warm-sage);
  color: #fffdf9;
}

.dot-num.unanswered {
  background: rgba(201, 123, 114, 0.16);
  color: var(--warm-brick-deep);
}

.all-questions {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.flat-item.missing {
  border-color: var(--risk-red);
}

.flat-q-title {
  display: flex;
  align-items: center;
  gap: 10px;
  font-weight: 600;
  margin-bottom: 12px;
}

.q-badge {
  width: 24px;
  height: 24px;
  border-radius: 6px;
  background: var(--brand-primary-light);
  color: var(--brand-primary);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  flex-shrink: 0;
}

.flat-radios {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.flat-submit {
  text-align: center;
  margin-top: 14px;
}

.pager-row {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
}

.report-hero {
  display: flex;
  align-items: center;
  gap: 20px;
  padding: 20px 22px;
  border-radius: 22px;
  background: #f8f3ea;
  margin-bottom: 18px;
}

.report-score {
  font-size: 38px;
  font-weight: 800;
  color: var(--brand-primary);
}

.report-score span {
  font-size: 14px;
  font-weight: 400;
}

.report-block {
  margin-bottom: 12px;
}

.block-label {
  font-size: 13px;
  font-weight: 600;
  margin-bottom: 4px;
  color: var(--brand-primary);
}

.block-text {
  margin: 0;
  line-height: 1.7;
  font-size: 14px;
}

.soft-notice {
  padding: 12px 16px;
  border-radius: 16px;
  background: var(--risk-orange-bg);
  font-size: 13.5px;
  line-height: 1.7;
}

@media (max-width: 1024px) {
  .scale-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 680px) {
  .scale-grid {
    grid-template-columns: 1fr;
  }
}
</style>
