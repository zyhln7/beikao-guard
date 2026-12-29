<template>
  <div v-loading="loading" class="checkin-page">
    <!-- 顶部简洁标题与按需查看画像/趋势入口 -->
    <div class="page-card top-bar">
      <div>
        <h2 class="top-title">压力打卡</h2>
        <p class="muted-text" style="margin: 4px 0 0">
          记录今天的心情、压力分值与日常小记，保存后可实时查看统计与变化。
        </p>
      </div>
      <div class="top-actions">
        <el-button plain @click="$router.push('/student/trends')">查看趋势曲线</el-button>
        <el-button type="primary" plain @click="$router.push('/student/portrait')">
          查看完整压力画像
        </el-button>
      </div>
    </div>

    <!-- 轻量、低打扰的连续压力偏高联动提示（非弹窗、无刺眼边框，支持当天忽略） -->
    <Transition name="guide-fade">
      <div v-if="showAssessmentGuide" class="guide-card" role="status" aria-live="polite">
        <div class="guide-left">
          <span class="guide-dot" aria-hidden="true"></span>
          <p class="guide-text">{{ assessmentGuideText }}</p>
        </div>
        <div class="guide-actions">
          <el-button type="primary" size="small" @click="goToAssessments">去测评</el-button>
          <el-button plain size="small" @click="dismissAssessmentGuide">暂不</el-button>
        </div>
      </div>
    </Transition>

    <!-- 主区域：左侧/上方记录表单 + 右侧同页实时统计 -->
    <div class="hero-grid">
      <!-- 打卡表单 -->
      <div class="page-card form-card">
        <div class="card-head">
          <div class="head-title-row">
            <h3 class="section-title" style="margin: 0">
              {{ editingId ? '编辑压力记录' : '记录今天' }}
            </h3>
            <el-tag v-if="!editingId && hasTodayRecord" size="small" type="success">今日已记录</el-tag>
            <el-tag v-else-if="!editingId" size="small" type="info">今日未记录</el-tag>
          </div>
          <el-button v-if="editingId" size="small" plain @click="resetForm">取消编辑</el-button>
        </div>

        <el-form ref="formRef" :model="form" :rules="rules" label-position="top" style="margin-top: 16px">
          <el-row :gutter="18">
            <el-col :xs="24" :sm="8">
              <el-form-item label="日期" prop="checkin_date">
                <el-date-picker
                  v-model="form.checkin_date"
                  type="date"
                  value-format="YYYY-MM-DD"
                  :disabled="Boolean(editingId)"
                  style="width: 100%"
                />
              </el-form-item>
            </el-col>
            <el-col :xs="24" :sm="8">
              <el-form-item prop="stress_score">
                <template #label>
                  <span class="slider-label">
                    压力值
                    <span class="risk-badge score-pill" :class="scoreClass(form.stress_score)">
                      {{ form.stress_score }} / 10
                    </span>
                  </span>
                </template>
                <el-slider v-model="form.stress_score" :min="1" :max="10" show-stops />
              </el-form-item>
            </el-col>
            <el-col :xs="24" :sm="8">
              <el-form-item>
                <template #label>
                  <span class="slider-label">
                    精力状态
                    <span class="energy-pill">{{ form.energy_score }} / 10</span>
                  </span>
                </template>
                <el-slider v-model="form.energy_score" :min="1" :max="10" show-stops />
              </el-form-item>
            </el-col>
          </el-row>

          <el-form-item label="心情状态" prop="mood_tag">
            <el-radio-group v-model="form.mood_tag" class="mood-group">
              <el-radio-button v-for="mood in MOOD_OPTIONS" :key="mood" :value="mood">
                {{ mood }}
              </el-radio-button>
            </el-radio-group>
          </el-form-item>

          <el-form-item label="日常小记（选填，受隐私授权保护）">
            <el-input
              v-model="form.mood_diary"
              type="textarea"
              :rows="2"
              placeholder="写下今天的日常小记、发生的事或备考状态..."
              maxlength="2000"
              show-word-limit
            />
          </el-form-item>

          <!-- 可折叠补充项：减少首屏填写负担，按需展开 -->
          <div class="extra-toggle">
            <el-button link type="primary" @click="showExtra = !showExtra">
              {{ showExtra ? '收起补充信息 ▲' : '补充躯体反应与触发事件（选填） ▼' }}
            </el-button>
            <span v-if="!showExtra && (form.somatic_symptoms.length || form.trigger_event)" class="muted-text">
              已填写 {{ form.somatic_symptoms.length }} 项反应{{ form.trigger_event ? ' · 含触发事件' : '' }}
            </span>
          </div>

          <div v-show="showExtra" class="extra-box">
            <el-form-item label="躯体反应（可多选）">
              <el-checkbox-group v-model="form.somatic_symptoms" class="symptom-group">
                <el-checkbox v-for="sym in SYMPTOM_OPTIONS" :key="sym" :value="sym" border>
                  {{ sym }}
                </el-checkbox>
              </el-checkbox-group>
            </el-form-item>
            <el-form-item label="主要压力触发事件" style="margin-bottom: 0">
              <el-input
                v-model="form.trigger_event"
                placeholder="例如：模考成绩波动、复习进度滞后"
                maxlength="200"
              />
            </el-form-item>
          </div>

          <div class="form-footer">
            <el-button type="primary" size="large" :loading="saving" @click="submitForm">
              {{ editingId ? '保存修改' : hasTodayRecord ? '更新今日记录' : '保存记录' }}
            </el-button>
            <el-button v-if="!editingId" plain @click="resetForm">清空重填</el-button>
          </div>
        </el-form>
      </div>

      <!-- 同页右侧：打卡统计面板 -->
      <div class="page-card stats-card">
        <h3 class="section-title">打卡统计</h3>

        <div class="kpi-grid">
          <div class="kpi-tile">
            <div class="kpi-label">本周打卡</div>
            <div class="kpi-value">{{ stats.weekCount }} <span>天</span></div>
          </div>
          <div class="kpi-tile">
            <div class="kpi-label">本月打卡</div>
            <div class="kpi-value">{{ stats.monthCount }} <span>天</span></div>
          </div>
          <div class="kpi-tile">
            <div class="kpi-label">连续打卡</div>
            <div class="kpi-value">{{ stats.streakDays }} <span>天</span></div>
            <div v-if="stats.streakNote" class="kpi-note">{{ stats.streakNote }}</div>
          </div>
          <div class="kpi-tile">
            <div class="kpi-label">近14天均压</div>
            <div class="kpi-value">{{ stats.avgStress14d }} <span>/ 10</span></div>
          </div>
        </div>

        <div class="week-strip-wrap">
          <div class="sub-label">近 7 天记录</div>
          <div class="week-strip">
            <div
              v-for="day in last7Days"
              :key="day.date"
              class="day-cell"
              :class="[day.record ? scoreClass(day.record.stress_score) : 'empty', { today: day.isToday }]"
              :title="day.record ? `${day.date} · ${day.record.mood_tag} · 压力 ${day.record.stress_score}` : `${day.date} · 未记录`"
            >
              <span class="day-week">{{ day.weekLabel }}</span>
              <span class="day-score">{{ day.record ? day.record.stress_score : '—' }}</span>
              <span class="day-mood">{{ day.record ? day.record.mood_tag : '未记' }}</span>
            </div>
          </div>
        </div>

        <div class="summary-meta">
          <span>累计记录 <strong>{{ allTotal }}</strong> 条</span>
          <span v-if="stats.topMood">近期常见情绪：<strong>{{ stats.topMood }}</strong></span>
        </div>
      </div>
    </div>

    <!-- 中间两栏：近期趋势简图 + 躯体反应统计 -->
    <div class="two-col">
      <div class="page-card">
        <div class="card-head">
          <h3 class="section-title" style="margin: 0">近期压力与精力趋势（14天）</h3>
          <el-button size="small" type="primary" link @click="$router.push('/student/trends')">
            完整趋势 →
          </el-button>
        </div>
        <div v-if="trend14d.length" ref="trendRef" class="chart-box"></div>
        <el-empty v-else description="暂无打卡数据，保存记录后即可查看趋势" />
      </div>
      <div class="page-card">
        <h3 class="section-title">近期常见躯体反应</h3>
        <div v-if="symptomStats.length" ref="symRef" class="chart-box"></div>
        <el-empty v-else description="近期暂无躯体反应记录" />
      </div>
    </div>

    <!-- 底部：历史统计记录表格 -->
    <div class="page-card">
      <div class="filter-bar">
        <h3 class="section-title" style="margin: 0">历史记录</h3>
        <div class="filters">
          <el-select v-model="filterMood" clearable placeholder="按心情筛选" style="width: 140px" @change="fetchList(1)">
            <el-option v-for="mood in MOOD_OPTIONS" :key="mood" :label="mood" :value="mood" />
          </el-select>
          <el-date-picker
            v-model="filterRange"
            type="daterange"
            value-format="YYYY-MM-DD"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            style="width: 240px"
            @change="fetchList(1)"
          />
        </div>
      </div>

      <el-table :data="items" stripe style="margin-top: 12px">
        <el-table-column prop="checkin_date" label="日期" width="115" />
        <el-table-column label="压力值" width="90">
          <template #default="{ row }">
            <span class="risk-badge" :class="scoreClass(row.stress_score)">{{ row.stress_score }} 分</span>
          </template>
        </el-table-column>
        <el-table-column prop="mood_tag" label="心情" width="80" />
        <el-table-column prop="energy_score" label="精力" width="65" />
        <el-table-column label="躯体反应" min-width="150">
          <template #default="{ row }">
            <el-tag
              v-for="s in row.somatic_symptoms"
              :key="s"
              size="small"
              type="info"
              style="margin-right: 4px"
            >
              {{ s }}
            </el-tag>
            <span v-if="!row.somatic_symptoms?.length" class="muted-text">无</span>
          </template>
        </el-table-column>
        <el-table-column prop="trigger_event" label="触发事件" min-width="140" />
        <el-table-column prop="mood_diary" label="日常小记" min-width="200" show-overflow-tooltip />
        <el-table-column label="操作" width="115" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="primary" link @click="startEdit(row)">编辑</el-button>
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
          @current-change="fetchList"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
/**
 * 考生端默认首页：【压力打卡与同页统计】。
 * 上方/主区域直接记录今日情绪与压力；右侧/下方实时展示周/月/连续打卡统计与趋势简图；
 * 完整五维压力画像通过右上角按钮与侧栏菜单按需查看。
 */
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import * as echarts from 'echarts'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '@/utils/request'
import { WARM_COLORS, warmAreaGradient, warmTooltip, warmXAxis, warmYAxis } from '@/utils/chartTheme'

// ==================== 连续压力偏高 → 引导量表测评配置（演示可直接调参） ====================
/** 触发提示所需的连续打卡天数/次数（默认 3；答辩演示可临时改为 1） */
const CONSECUTIVE_DAYS = 3
/** “压力值偏高”判定阈值（1-10 分制，默认 >= 7；演示可临时改为 1） */
const STRESS_HIGH_THRESHOLD = 7
/** “精力状态偏低”辅助阈值（1-10 分制，默认 <= 4） */
const ENERGY_LOW_THRESHOLD = 4
/** 演示强制展示开关（默认 false；改为 true 或访问 ?demoGuide=1 可直接预览） */
const DEMO_FORCE_SHOW = false
/** 当天“暂不提示”状态持久化键名 */
const GUIDE_DISMISS_STORAGE_KEY = 'esg_assessment_guide_dismissed_date'

const route = useRoute()
const router = useRouter()

const MOOD_OPTIONS = ['平静', '充实', '平稳', '紧张', '焦虑', '烦躁', '紧绷', '低落']
const SYMPTOM_OPTIONS = ['失眠', '早醒', '心悸', '头晕', '疲惫', '胃部不适', '肩颈酸痛', '食欲不振']
const WEEK_NAMES = ['日', '一', '二', '三', '四', '五', '六']

const formatLocalDate = (d) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
const todayStr = () => formatLocalDate(new Date())

const loading = ref(false)
const saving = ref(false)
const editingId = ref(null)
const showExtra = ref(false)
const formRef = ref(null)
const hasTodayRecord = ref(false)

const form = reactive({
  checkin_date: todayStr(),
  stress_score: 5,
  mood_tag: '平静',
  energy_score: 6,
  somatic_symptoms: [],
  trigger_event: '',
  mood_diary: '',
})

const rules = {
  checkin_date: [{ required: true, message: '请选择日期', trigger: 'change' }],
  stress_score: [{ required: true, message: '请选择压力值', trigger: 'change' }],
  mood_tag: [{ required: true, message: '请选择心情状态', trigger: 'change' }],
}

const items = ref([])
const total = ref(0)
const allTotal = ref(0)
const page = ref(1)
const recentRecords = ref([])
const trend14d = ref([])
const symptomStats = ref([])
const filterMood = ref('')
const filterRange = ref(null)
const dismissedDate = ref(readDismissedDate())
const demoDismissed = ref(false)

function readDismissedDate() {
  try {
    return window.localStorage.getItem(GUIDE_DISMISS_STORAGE_KEY) || ''
  } catch {
    return ''
  }
}

function parseDateMs(dateStr) {
  const [y, m, d] = String(dateStr).split('-').map(Number)
  return new Date(y, m - 1, d).getTime()
}

/** 评估近期连续打卡记录是否满足“引导量表测评”条件 */
const assessmentGuideEval = computed(() => {
  const byDate = new Map()
  recentRecords.value.forEach((rec) => {
    const prev = byDate.get(rec.checkin_date)
    if (!prev || Number(rec.stress_score) >= Number(prev.stress_score)) {
      byDate.set(rec.checkin_date, rec)
    }
  })

  const sorted = Array.from(byDate.values()).sort((a, b) =>
    b.checkin_date.localeCompare(a.checkin_date),
  )
  const slice = sorted.slice(0, CONSECUTIVE_DAYS)
  if (slice.length < CONSECUTIVE_DAYS) return { matched: false, message: '' }

  const allHighStress = slice.every((r) => Number(r.stress_score) >= STRESS_HIGH_THRESHOLD)
  const allLowEnergy = slice.every((r) => Number(r.energy_score ?? 10) <= ENERGY_LOW_THRESHOLD)
  if (!allHighStress && !allLowEnergy) return { matched: false, message: '' }

  // 区分严格连续自然日与非相邻的连续几次打卡记录，保证提示表述准确
  let strictConsecutiveDays = true
  for (let i = 0; i < slice.length - 1; i += 1) {
    const diffDays = Math.round(
      (parseDateMs(slice[i].checkin_date) - parseDateMs(slice[i + 1].checkin_date)) / 86400000,
    )
    if (diffDays !== 1) {
      strictConsecutiveDays = false
      break
    }
  }
  const unit = strictConsecutiveDays ? '天' : '次'
  const reason = allHighStress ? '压力值偏高' : '精力分偏低'
  return {
    matched: true,
    message: `近 ${CONSECUTIVE_DAYS} ${unit}记录的${reason}，如果想更具体地了解当前状态，可以花 2 分钟做一次量表测评。`,
  }
})

const isDemoGuideMode = computed(
  () => DEMO_FORCE_SHOW || route.query.demoGuide === '1',
)

const showAssessmentGuide = computed(() => {
  if (isDemoGuideMode.value) return !demoDismissed.value
  if (dismissedDate.value === todayStr()) return false
  return assessmentGuideEval.value.matched
})

const assessmentGuideText = computed(() => {
  if (assessmentGuideEval.value.matched) return assessmentGuideEval.value.message
  return `近 ${CONSECUTIVE_DAYS} 天记录的压力值偏高，如果想更具体地了解当前状态，可以花 2 分钟做一次量表测评。`
})

function dismissAssessmentGuide() {
  const today = todayStr()
  dismissedDate.value = today
  demoDismissed.value = true
  try {
    window.localStorage.setItem(GUIDE_DISMISS_STORAGE_KEY, today)
  } catch {
    // 忽略隐私模式下 localStorage 写入受限的情况
  }
}

function goToAssessments() {
  router.push('/student/assessments')
}

const trendRef = ref(null)
const symRef = ref(null)
let trendChart = null
let symChart = null

function scoreClass(score) {
  if (score >= 9) return 'risk-3'
  if (score >= 7) return 'risk-2'
  if (score >= 5) return 'risk-1'
  return 'risk-0'
}

/** 根据近 50 条打卡记录与近 14 天趋势即时计算同页统计指标 */
const stats = computed(() => {
  const now = new Date()
  now.setHours(0, 0, 0, 0)
  const todayKey = formatLocalDate(now)

  // 计算本周周一 00:00
  const dayOfWeek = now.getDay() || 7
  const weekStart = new Date(now)
  weekStart.setDate(now.getDate() - (dayOfWeek - 1))
  const weekStartKey = formatLocalDate(weekStart)
  const monthPrefix = todayKey.slice(0, 7)

  const dateSet = new Set(recentRecords.value.map((r) => r.checkin_date))
  let weekCount = 0
  let monthCount = 0
  dateSet.forEach((d) => {
    if (d >= weekStartKey && d <= todayKey) weekCount += 1
    if (d.startsWith(monthPrefix)) monthCount += 1
  })

  // 连续打卡天数（若今日未记但昨日已记，展示截至昨日的连续天数并附说明）
  let cursor = new Date(now)
  let streakNote = ''
  if (!dateSet.has(todayKey)) {
    const yesterday = new Date(now)
    yesterday.setDate(now.getDate() - 1)
    if (dateSet.has(formatLocalDate(yesterday))) {
      cursor = yesterday
      streakNote = '截至昨日'
    }
  }
  let streakDays = 0
  while (dateSet.has(formatLocalDate(cursor))) {
    streakDays += 1
    cursor.setDate(cursor.getDate() - 1)
  }

  // 近 14 天平均压力
  let avgStress14d = '—'
  let topMood = ''
  if (trend14d.value.length) {
    const sum = trend14d.value.reduce((acc, i) => acc + Number(i.stress_score || 0), 0)
    avgStress14d = (sum / trend14d.value.length).toFixed(1)
    const counter = {}
    trend14d.value.forEach((i) => {
      if (i.mood_tag) counter[i.mood_tag] = (counter[i.mood_tag] || 0) + 1
    })
    topMood = Object.entries(counter).sort((a, b) => b[1] - a[1])[0]?.[0] || ''
  }

  return { weekCount, monthCount, streakDays, streakNote, avgStress14d, topMood }
})

/** 生成近 7 天打卡日历条 */
const last7Days = computed(() => {
  const byDate = new Map(recentRecords.value.map((r) => [r.checkin_date, r]))
  const todayKey = todayStr()
  const result = []
  for (let i = 6; i >= 0; i -= 1) {
    const d = new Date()
    d.setHours(0, 0, 0, 0)
    d.setDate(d.getDate() - i)
    const key = formatLocalDate(d)
    result.push({
      date: key,
      weekLabel: key === todayKey ? '今天' : `周${WEEK_NAMES[d.getDay()]}`,
      isToday: key === todayKey,
      record: byDate.get(key) || null,
    })
  }
  return result
})

function renderCharts() {
  if (trend14d.value.length && trendRef.value) {
    trendChart = trendChart || echarts.init(trendRef.value)
    trendChart.setOption({
      backgroundColor: 'transparent',
      tooltip: warmTooltip('axis'),
      legend: { data: ['压力值', '精力状态'], bottom: 0, textStyle: { color: WARM_COLORS.axisText } },
      grid: { top: 22, left: 36, right: 18, bottom: 44 },
      xAxis: warmXAxis(trend14d.value.map((i) => i.date.slice(5))),
      yAxis: warmYAxis({ min: 0, max: 10 }),
      series: [
        {
          name: '压力值',
          type: 'line',
          smooth: true,
          symbolSize: 7,
          data: trend14d.value.map((i) => i.stress_score),
          lineStyle: { color: WARM_COLORS.apricot, width: 2.6 },
          itemStyle: { color: WARM_COLORS.apricot },
          areaStyle: { color: warmAreaGradient(WARM_COLORS.apricot, 0.22, 0.01) },
        },
        {
          name: '精力状态',
          type: 'line',
          smooth: true,
          symbolSize: 7,
          data: trend14d.value.map((i) => i.energy_score),
          lineStyle: { color: WARM_COLORS.sage, width: 2.6 },
          itemStyle: { color: WARM_COLORS.sage },
          areaStyle: { color: warmAreaGradient(WARM_COLORS.sage, 0.20, 0.01) },
        },
      ],
    })
  }
  if (symptomStats.value.length && symRef.value) {
    symChart = symChart || echarts.init(symRef.value)
    const sorted = [...symptomStats.value].reverse()
    symChart.setOption({
      backgroundColor: 'transparent',
      tooltip: warmTooltip('axis'),
      grid: { top: 14, left: 74, right: 24, bottom: 24 },
      xAxis: {
        type: 'value',
        minInterval: 1,
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: WARM_COLORS.axisText },
        splitLine: { lineStyle: { color: WARM_COLORS.gridLine, type: 'dashed' } },
      },
      yAxis: {
        type: 'category',
        data: sorted.map((i) => i.name),
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: WARM_COLORS.labelText },
      },
      series: [
        {
          type: 'bar',
          data: sorted.map((i) => i.count),
          barWidth: 16,
          itemStyle: { color: WARM_COLORS.sageSoft, borderRadius: [0, 10, 10, 0] },
        },
      ],
    })
  }
}

async function fetchStatsWindow() {
  const data = await request.get('/student/checkins', { params: { page: 1, page_size: 50 } })
  recentRecords.value = data.items || []
  allTotal.value = data.total || 0
  hasTodayRecord.value = Boolean(data.today_checkin)
  trend14d.value = data.trend_14d || []
  symptomStats.value = data.symptom_stats || []
  return data
}

async function fetchList(targetPage = 1, syncStats = false) {
  loading.value = true
  page.value = targetPage
  try {
    const params = { page: targetPage, page_size: 10 }
    if (filterMood.value) params.mood_tag = filterMood.value
    if (filterRange.value?.length === 2) {
      params.start_date = filterRange.value[0]
      params.end_date = filterRange.value[1]
    }
    const [data, statsData] = await Promise.all([
      request.get('/student/checkins', { params }),
      syncStats ? fetchStatsWindow() : Promise.resolve(null),
    ])
    items.value = data.items || []
    total.value = data.total || 0

    const refData = statsData || data
    if (!syncStats) {
      trend14d.value = refData.trend_14d || []
      symptomStats.value = refData.symptom_stats || []
      hasTodayRecord.value = Boolean(refData.today_checkin)
    }

    // 初次加载若今日已记录且不在编辑态，回显今日内容便于直接调整
    if (!editingId.value && refData.today_checkin && targetPage === 1 && !filterMood.value && syncStats) {
      fillForm(refData.today_checkin)
    }
    await nextTick()
    renderCharts()
  } finally {
    loading.value = false
  }
}

function fillForm(row) {
  form.checkin_date = row.checkin_date
  form.stress_score = row.stress_score
  form.mood_tag = row.mood_tag
  form.energy_score = row.energy_score
  form.somatic_symptoms = [...(row.somatic_symptoms || [])]
  form.trigger_event = row.trigger_event || ''
  form.mood_diary = row.mood_diary || ''
  if (form.somatic_symptoms.length || form.trigger_event) showExtra.value = true
}

function startEdit(row) {
  editingId.value = row.id
  fillForm(row)
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

function resetForm() {
  editingId.value = null
  form.checkin_date = todayStr()
  form.stress_score = 5
  form.mood_tag = '平静'
  form.energy_score = 6
  form.somatic_symptoms = []
  form.trigger_event = ''
  form.mood_diary = ''
  showExtra.value = false
}

async function submitForm() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  saving.value = true
  try {
    const payload = {
      checkin_date: form.checkin_date,
      stress_score: form.stress_score,
      mood_tag: form.mood_tag,
      energy_score: form.energy_score,
      somatic_symptoms: form.somatic_symptoms,
      trigger_event: form.trigger_event || null,
      mood_diary: form.mood_diary || null,
    }
    const res = editingId.value
      ? await request.put(`/student/checkins/${editingId.value}`, payload)
      : await request.post('/student/checkins', payload)
    ElMessage.success(editingId.value ? '记录已更新' : '打卡已保存')
    if (res.care_hint) {
      ElMessage({ message: res.care_hint, type: 'warning', duration: 6000 })
    }
    editingId.value = null
    await fetchList(1, true)
  } finally {
    saving.value = false
  }
}

async function removeItem(row) {
  const ok = await ElMessageBox.confirm(`确认删除 ${row.checkin_date} 的记录吗？`, '确认删除', {
    type: 'warning',
  }).catch(() => false)
  if (!ok) return
  await request.delete(`/student/checkins/${row.id}`)
  ElMessage.success('记录已删除')
  await fetchList(page.value, true)
}

function handleResize() {
  trendChart?.resize()
  symChart?.resize()
}

onMounted(() => {
  fetchList(1, true)
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  trendChart?.dispose()
  symChart?.dispose()
})
</script>

<style scoped>
.checkin-page {
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.top-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
  padding: 20px 26px;
}

.top-title {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
  color: var(--text-main);
}

.top-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

/* 轻量联动提示条：温暖米杏底色，无边框、非弹窗、低打扰 */
.guide-card {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
  padding: 15px 22px;
  border-radius: 22px;
  background: #f9f2e7;
  box-shadow: 0 6px 20px rgba(74, 65, 55, 0.045);
}

.guide-left {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 240px;
  flex: 1;
}

.guide-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: var(--warm-apricot);
  flex-shrink: 0;
}

.guide-text {
  margin: 0;
  font-size: 14px;
  line-height: 1.65;
  color: var(--text-body);
}

.guide-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.guide-fade-enter-active,
.guide-fade-leave-active {
  transition: opacity 0.25s ease, transform 0.25s ease;
}

.guide-fade-enter-from,
.guide-fade-leave-to {
  opacity: 0;
  transform: translateY(-6px);
}

.hero-grid {
  display: grid;
  grid-template-columns: 1.25fr 0.85fr;
  gap: 22px;
  align-items: start;
}

.card-head,
.filter-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.head-title-row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.slider-label {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.score-pill {
  padding: 2px 10px;
  font-size: 12px;
}

.energy-pill {
  display: inline-flex;
  align-items: center;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  background: rgba(107, 144, 128, 0.14);
  color: var(--warm-sage-deep);
}

.mood-group,
.symptom-group {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.extra-toggle {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 10px;
}

.extra-box {
  padding: 16px 18px;
  border-radius: 20px;
  background: #f8f4ec;
  margin-bottom: 16px;
}

.form-footer {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 10px;
}

/* 同页统计卡片 */
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.kpi-tile {
  padding: 16px 18px;
  border-radius: 20px;
  background: #f8f4ec;
}

.kpi-label {
  font-size: 12.5px;
  color: var(--text-secondary);
}

.kpi-value {
  margin-top: 6px;
  font-size: 26px;
  font-weight: 600;
  color: var(--text-main);
  font-variant-numeric: tabular-nums;
}

.kpi-value span {
  font-size: 13px;
  font-weight: 400;
  color: var(--text-secondary);
}

.kpi-note {
  margin-top: 2px;
  font-size: 11.5px;
  color: var(--text-tertiary);
}

.week-strip-wrap {
  margin-top: 20px;
}

.sub-label {
  font-size: 13px;
  font-weight: 500;
  color: var(--text-secondary);
  margin-bottom: 10px;
}

.week-strip {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 7px;
}

.day-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  padding: 10px 4px;
  border-radius: 16px;
  text-align: center;
}

.day-cell.empty {
  background: #f7f3ec;
  color: var(--text-tertiary);
}

.day-cell.today {
  box-shadow: 0 0 0 1.5px rgba(107, 144, 128, 0.55) inset;
}

.day-week {
  font-size: 11px;
  opacity: 0.85;
}

.day-score {
  font-size: 16px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.day-mood {
  font-size: 10.5px;
  opacity: 0.9;
}

.summary-meta {
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 18px;
  padding-top: 14px;
  border-top: 1px solid #ece6dd;
  font-size: 13px;
  color: var(--text-secondary);
}

.summary-meta strong {
  color: var(--text-main);
}

.filters {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.two-col {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 22px;
}

.chart-box {
  width: 100%;
  height: 255px;
}

.pager-row {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
}

@media (max-width: 1080px) {
  .hero-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 960px) {
  .two-col {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 560px) {
  .week-strip {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}
</style>
