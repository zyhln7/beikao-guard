<template>
  <div v-loading="loading" class="review-page">
    <!-- 顶部月份切换与当月汇总 -->
    <div class="page-card top-bar">
      <div>
        <h2 class="top-title">回顾小记</h2>
        <p class="muted-text" style="margin: 4px 0 0">
          {{ monthLabel }}：已打卡 <strong>{{ monthStats.checkedDays }}</strong> 天 · 写有小记 <strong>{{ monthStats.noteDays }}</strong> 天
        </p>
      </div>

      <div class="month-controls">
        <el-button plain @click="shiftMonth(-1)">上个月</el-button>
        <div class="month-current">{{ monthLabel }}</div>
        <el-button plain @click="shiftMonth(1)">下个月</el-button>
        <el-button type="primary" plain @click="goToday">今天</el-button>
      </div>
    </div>

    <!-- 主体：左月历记录表 + 右当日详情面板 -->
    <div class="review-grid">
      <!-- 左侧：月历网格 -->
      <div class="page-card calendar-card">
        <div class="weekday-row">
          <div v-for="w in WEEKDAYS" :key="w" class="weekday-cell">{{ w }}</div>
        </div>

        <div class="calendar-grid">
          <button
            v-for="cell in calendarCells"
            :key="cell.date"
            type="button"
            class="day-cell"
            :class="{
              outside: !cell.inCurrentMonth,
              today: cell.isToday,
              selected: cell.date === selectedDate,
              'has-record': cell.records.length > 0,
              'has-note': cell.hasNote,
            }"
            @click="selectCell(cell)"
          >
            <div class="cell-head">
              <span class="day-num">{{ cell.day }}</span>
              <span v-if="cell.hasNote" class="note-tag" title="含日常小记">记</span>
              <span v-else-if="cell.isToday" class="today-dot" title="今天"></span>
            </div>

            <div v-if="cell.primary" class="cell-body">
              <span class="mood-chip" :class="scoreClass(cell.primary.stress_score)">
                <span class="mood-dot"></span>
                {{ cell.primary.mood_tag }}
              </span>
              <div class="cell-meta">
                <span>压力 {{ cell.primary.stress_score }}</span>
                <span v-if="cell.records.length > 1" class="multi-count">+{{ cell.records.length - 1 }}</span>
              </div>
            </div>
            <div v-else class="cell-empty"></div>
          </button>
        </div>

        <!-- 简洁低饱和图例 -->
        <div class="legend-row">
          <span class="legend-item"><span class="lg-dot risk-0-bg"></span>平稳 (1-4)</span>
          <span class="legend-item"><span class="lg-dot risk-1-bg"></span>轻度关注 (5-6)</span>
          <span class="legend-item"><span class="lg-dot risk-2-bg"></span>中度预警 (7-8)</span>
          <span class="legend-item"><span class="lg-dot risk-3-bg"></span>高风险 (9-10)</span>
          <span class="legend-divider"></span>
          <span class="legend-item"><span class="note-tag inline">记</span>含日常小记</span>
          <span class="legend-item"><span class="lg-dot empty-bg"></span>未打卡</span>
        </div>
      </div>

      <!-- 右侧：当日详情卡片 -->
      <div class="page-card detail-card">
        <div class="detail-head">
          <div>
            <div class="detail-date-row">
              <h3 class="detail-date">{{ selectedDateLabel }}</h3>
              <el-tag v-if="selectedDate === todayKey" size="small" type="success">今天</el-tag>
            </div>
            <div class="muted-text">{{ selectedWeekday }}</div>
          </div>
          <el-button size="small" plain @click="$router.push('/student/checkins')">
            去压力打卡
          </el-button>
        </div>

        <Transition name="panel-fade" mode="out-in">
          <div :key="selectedDate" class="detail-body">
            <template v-if="selectedRecords.length">
              <div
                v-for="(rec, idx) in selectedRecords"
                :key="rec.id || `${rec.checkin_date}-${idx}`"
                class="record-card"
              >
                <div class="record-top">
                  <div class="record-badges">
                    <span class="mood-badge">{{ rec.mood_tag }}</span>
                    <span class="risk-badge" :class="scoreClass(rec.stress_score)">
                      压力 {{ rec.stress_score }}/10 · {{ stressLevelLabel(rec.stress_score) }}
                    </span>
                  </div>
                  <span v-if="formatClock(rec.created_at)" class="record-time">
                    {{ formatClock(rec.created_at) }}
                  </span>
                </div>

                <div class="record-metrics">
                  <span>精力状态：<strong>{{ rec.energy_score ?? '—' }}</strong> / 10</span>
                  <span v-if="rec.trigger_event">触发事件：<strong>{{ rec.trigger_event }}</strong></span>
                </div>

                <div v-if="rec.somatic_symptoms?.length" class="symptom-row">
                  <el-tag
                    v-for="sym in rec.somatic_symptoms"
                    :key="sym"
                    size="small"
                    type="info"
                  >
                    {{ sym }}
                  </el-tag>
                </div>

                <div class="note-section">
                  <div class="note-title">日常小记</div>
                  <p v-if="hasDiaryText(rec)" class="note-content">{{ rec.mood_diary }}</p>
                  <p v-else class="note-empty">未填写日常小记</p>
                </div>
              </div>
            </template>

            <div v-else class="empty-panel">
              <el-empty description="当天暂无记录" :image-size="76">
                <el-button type="primary" plain @click="$router.push('/student/checkins')">
                  前往打卡
                </el-button>
              </el-empty>
            </div>
          </div>
        </Transition>
      </div>
    </div>
  </div>
</template>

<script setup>
/**
 * 考生端【回顾小记】页面：
 * 复用现有 /student/checkins 查询接口，以月度日历呈现历史打卡与“日常小记”分布，
 * 点击任意日期在右侧平滑查看当日全部记录详情。
 */
import { computed, onMounted, ref } from 'vue'
import request from '@/utils/request'

const WEEKDAYS = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
const WEEKDAY_FULL = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六']

const pad2 = (n) => String(n).padStart(2, '0')
const formatDateKey = (d) => `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`
const todayObj = new Date()
const todayKey = formatDateKey(todayObj)

const loading = ref(false)
const viewYear = ref(todayObj.getFullYear())
const viewMonth = ref(todayObj.getMonth()) // 0-11
const selectedDate = ref(todayKey)
const monthRecords = ref([])

const monthLabel = computed(() => `${viewYear.value} 年 ${viewMonth.value + 1} 月`)

const selectedDateLabel = computed(() => {
  const [y, m, d] = selectedDate.value.split('-').map(Number)
  return `${y}年${m}月${d}日`
})

const selectedWeekday = computed(() => {
  const [y, m, d] = selectedDate.value.split('-').map(Number)
  return WEEKDAY_FULL[new Date(y, m - 1, d).getDay()]
})

function hasDiaryText(rec) {
  return Boolean(rec?.mood_diary && String(rec.mood_diary).trim().length > 0)
}

function scoreClass(score) {
  if (score >= 9) return 'risk-3'
  if (score >= 7) return 'risk-2'
  if (score >= 5) return 'risk-1'
  return 'risk-0'
}

function stressLevelLabel(score) {
  if (score >= 9) return '高风险提醒'
  if (score >= 7) return '中度预警'
  if (score >= 5) return '轻度关注'
  return '平稳'
}

function formatClock(val) {
  if (!val) return ''
  const str = String(val).replace('T', ' ')
  return str.length >= 16 ? str.slice(11, 16) : ''
}

/** 按日期聚合记录，并按创建时间升序排列 */
const recordsByDate = computed(() => {
  const map = new Map()
  monthRecords.value.forEach((rec) => {
    const key = rec.checkin_date
    if (!map.has(key)) map.set(key, [])
    map.get(key).push(rec)
  })
  map.forEach((list) => {
    list.sort((a, b) => {
      const ta = a.created_at || ''
      const tb = b.created_at || ''
      if (ta && tb && ta !== tb) return ta.localeCompare(tb)
      return (a.id || 0) - (b.id || 0)
    })
  })
  return map
})

/** 当月汇总：已打卡天数 & 写有日常小记的天数 */
const monthStats = computed(() => {
  const prefix = `${viewYear.value}-${pad2(viewMonth.value + 1)}-`
  let checkedDays = 0
  let noteDays = 0
  recordsByDate.value.forEach((list, dateKey) => {
    if (!dateKey.startsWith(prefix)) return
    if (list.length > 0) checkedDays += 1
    if (list.some(hasDiaryText)) noteDays += 1
  })
  return { checkedDays, noteDays }
})

/** 构建周一至周日对齐的月历网格（补齐首尾相邻月日期） */
const calendarCells = computed(() => {
  const y = viewYear.value
  const m = viewMonth.value
  const firstDay = new Date(y, m, 1)
  const daysInMonth = new Date(y, m + 1, 0).getDate()
  // 将 JS 周日(0)..周六(6) 映射为周一(0)..周日(6)
  const leadingOffset = (firstDay.getDay() + 6) % 7
  const totalSlots = Math.ceil((leadingOffset + daysInMonth) / 7) * 7

  const cells = []
  for (let i = 0; i < totalSlots; i += 1) {
    const d = new Date(y, m, 1 - leadingOffset + i)
    const dateKey = formatDateKey(d)
    const records = recordsByDate.value.get(dateKey) || []
    cells.push({
      date: dateKey,
      day: d.getDate(),
      year: d.getFullYear(),
      month: d.getMonth(),
      inCurrentMonth: d.getMonth() === m && d.getFullYear() === y,
      isToday: dateKey === todayKey,
      records,
      primary: records.length ? records[records.length - 1] : null,
      hasNote: records.some(hasDiaryText),
    })
  }
  return cells
})

const selectedRecords = computed(() => recordsByDate.value.get(selectedDate.value) || [])

async function fetchMonthRecords(year = viewYear.value, month = viewMonth.value) {
  loading.value = true
  try {
    const startDate = formatDateKey(new Date(year, month, 1))
    const endDate = formatDateKey(new Date(year, month + 1, 0))
    const collected = []
    let page = 1
    let total = 0
    do {
      const data = await request.get('/student/checkins', {
        params: { start_date: startDate, end_date: endDate, page, page_size: 50 },
      })
      const items = data.items || []
      collected.push(...items)
      total = Number(data.total || items.length)
      if (!items.length || collected.length >= total) break
      page += 1
    } while (page <= 10)
    monthRecords.value = collected
  } finally {
    loading.value = false
  }
}

async function shiftMonth(delta) {
  const next = new Date(viewYear.value, viewMonth.value + delta, 1)
  viewYear.value = next.getFullYear()
  viewMonth.value = next.getMonth()
  const isCurrent = viewYear.value === todayObj.getFullYear() && viewMonth.value === todayObj.getMonth()
  selectedDate.value = isCurrent ? todayKey : formatDateKey(next)
  await fetchMonthRecords(viewYear.value, viewMonth.value)
}

async function goToday() {
  const sameMonth = viewYear.value === todayObj.getFullYear() && viewMonth.value === todayObj.getMonth()
  viewYear.value = todayObj.getFullYear()
  viewMonth.value = todayObj.getMonth()
  selectedDate.value = todayKey
  if (!sameMonth) {
    await fetchMonthRecords(viewYear.value, viewMonth.value)
  }
}

async function selectCell(cell) {
  selectedDate.value = cell.date
  if (!cell.inCurrentMonth) {
    viewYear.value = cell.year
    viewMonth.value = cell.month
    await fetchMonthRecords(viewYear.value, viewMonth.value)
  }
}

onMounted(() => {
  fetchMonthRecords()
})
</script>

<style scoped>
.review-page {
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

.month-controls {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.month-current {
  min-width: 112px;
  text-align: center;
  font-size: 15px;
  font-weight: 600;
  color: var(--text-main);
  font-variant-numeric: tabular-nums;
}

.review-grid {
  display: grid;
  grid-template-columns: 1.32fr 0.88fr;
  gap: 22px;
  align-items: start;
}

/* 左侧月历网格 */
.weekday-row {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 8px;
  margin-bottom: 10px;
}

.weekday-cell {
  text-align: center;
  font-size: 12.5px;
  font-weight: 500;
  color: var(--text-secondary);
  padding: 4px 0;
}

.calendar-grid {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 8px;
}

.day-cell {
  min-height: 86px;
  padding: 10px 9px;
  border-radius: 18px;
  border: none;
  background: #faf7f2;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  text-align: left;
  cursor: pointer;
  font-family: inherit;
  transition: background-color 0.2s ease, box-shadow 0.2s ease, transform 0.18s ease;
}

.day-cell:hover {
  background: #f2ece1;
  transform: translateY(-1px);
}

.day-cell.outside {
  opacity: 0.42;
}

.day-cell.has-record {
  background: #f5f0e7;
}

.day-cell.has-note {
  background: #f2e3d8;
  box-shadow: none;
}

.day-cell.today .day-num {
  color: var(--warm-sage-deep);
  font-weight: 700;
}

.day-cell.selected {
  background: #fffdf9;
  box-shadow: 0 0 0 2px rgba(107, 144, 128, 0.65) inset, 0 8px 20px rgba(74, 65, 55, 0.06);
}

.cell-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 4px;
}

.day-num {
  font-size: 13.5px;
  font-weight: 500;
  color: var(--text-main);
  font-variant-numeric: tabular-nums;
}

.note-tag {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  border-radius: 6px;
  font-size: 10.5px;
  font-weight: 600;
  color: #8c4a2b;
  background: #e3c8b4;
}

.note-tag.inline {
  width: 17px;
  height: 17px;
}

.today-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--warm-sage);
}

.cell-body {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-top: 6px;
}

.mood-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 7px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 500;
  line-height: 1.4;
  width: fit-content;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.mood-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: currentColor;
  flex-shrink: 0;
}

.cell-meta {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 11px;
  color: var(--text-secondary);
  font-variant-numeric: tabular-nums;
}

.multi-count {
  padding: 0 5px;
  border-radius: 999px;
  background: rgba(142, 133, 123, 0.16);
  font-size: 10px;
}

.cell-empty {
  height: 12px;
}

.legend-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 18px;
  padding-top: 14px;
  border-top: 1px solid #ece6dd;
  font-size: 12px;
  color: var(--text-secondary);
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.legend-divider {
  width: 1px;
  height: 12px;
  background: #e2dad0;
}

.lg-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
}

.risk-0-bg { background: #5d8a7b; }
.risk-1-bg { background: #d9a441; }
.risk-2-bg { background: #e66e2e; }
.risk-3-bg { background: #c0392b; }
.empty-bg { background: #dcd7d0; }

/* 右侧当日详情卡片 */
.detail-card {
  position: sticky;
  top: 110px;
}

.detail-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  padding-bottom: 16px;
  border-bottom: 1px solid #ece6dd;
}

.detail-date-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.detail-date {
  margin: 0;
  font-size: 19px;
  font-weight: 600;
  color: var(--text-main);
  font-variant-numeric: tabular-nums;
}

.detail-body {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.record-card {
  padding: 18px 20px;
  border-radius: 20px;
  background: #f8f4ec;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.record-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.record-badges {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.mood-badge {
  display: inline-flex;
  align-items: center;
  padding: 4px 12px;
  border-radius: 999px;
  background: #fffdf9;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-main);
}

.record-time {
  font-size: 12px;
  color: var(--text-tertiary);
  font-variant-numeric: tabular-nums;
}

.record-metrics {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  font-size: 13px;
  color: var(--text-secondary);
}

.record-metrics strong {
  color: var(--text-main);
}

.symptom-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.note-section {
  padding: 14px 16px;
  border-radius: 16px;
  background: #fffdf9;
}

.note-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
  margin-bottom: 6px;
}

.note-content {
  margin: 0;
  font-size: 14px;
  line-height: 1.8;
  color: var(--text-body);
  white-space: pre-wrap;
  word-break: break-word;
}

.note-empty {
  margin: 0;
  font-size: 13.5px;
  color: var(--text-tertiary);
}

.empty-panel {
  padding: 20px 0;
}

/* 切换日期时的轻柔过渡 */
.panel-fade-enter-active,
.panel-fade-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.panel-fade-enter-from {
  opacity: 0;
  transform: translateY(6px);
}

.panel-fade-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

@media (max-width: 1120px) {
  .review-grid {
    grid-template-columns: 1fr;
  }

  .detail-card {
    position: static;
  }
}

@media (max-width: 640px) {
  .top-bar {
    padding: 18px 16px;
  }

  .month-controls {
    width: 100%;
    justify-content: space-between;
    gap: 6px;
  }

  .month-current {
    min-width: auto;
    font-size: 14px;
  }

  .calendar-grid,
  .weekday-row {
    gap: 4px;
  }

  .weekday-cell {
    font-size: 11px;
  }

  .day-cell {
    min-height: 62px;
    padding: 5px 4px;
    border-radius: 12px;
  }

  .day-num {
    font-size: 12px;
  }

  .note-tag {
    width: 15px;
    height: 15px;
    font-size: 9.5px;
  }

  .mood-chip {
    font-size: 9.5px;
    padding: 1px 4px;
    gap: 3px;
  }

  .cell-meta {
    font-size: 9.5px;
  }

  .legend-row {
    gap: 8px;
    font-size: 11px;
  }
}
</style>
