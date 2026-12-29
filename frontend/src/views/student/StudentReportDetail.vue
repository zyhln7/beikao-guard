<template>
  <div v-loading="loading" class="report-page">
    <!-- 顶部操作栏（打印时自动隐藏） -->
    <div class="action-bar no-print">
      <el-button @click="$router.push('/student/assessments')">← 返回测评列表</el-button>
      <el-button type="primary" @click="printReport">打印 / 导出 PDF 报告</el-button>
    </div>

    <div v-if="report" class="page-card report-sheet">
      <header class="sheet-header">
        <div>
          <div class="sheet-tag">个人心理测评解读报告</div>
          <h1 class="sheet-title">{{ report.scale_name }}</h1>
          <div class="muted-text">
            测评时间：{{ formatTime(report.created_at) }}
            ｜ 用时：{{ report.duration_seconds }} 秒
            ｜ 量表编码：{{ report.scale_code }}
          </div>
        </div>
        <div class="score-box">
          <div class="score-num">{{ report.total_score }} <span>/ {{ report.max_score }}</span></div>
          <span class="risk-badge" :class="`risk-${report.warning_level}`">
            {{ gentleWarningText(report.warning_level, report.level_name) }}
          </span>
          <div v-if="report.score_delta !== null" class="muted-text" style="margin-top: 6px">
            较上次{{ report.score_delta > 0 ? `上升 +${report.score_delta}` : report.score_delta < 0 ? `下降 ${report.score_delta}` : '持平' }} 分
          </div>
        </div>
      </header>

      <el-alert
        v-if="report.hotline_tip"
        type="error"
        :closable="false"
        show-icon
        style="margin: 16px 0"
        title="高风险支持提示"
        :description="report.hotline_tip"
      />

      <!-- 维度对标图表：柱状 + 雷达双视图 -->
      <section class="two-col" style="margin-top: 18px">
        <div class="sub-box">
          <h3 class="sub-title">五维得分对标柱状图</h3>
          <div ref="barRef" class="chart-box"></div>
        </div>
        <div class="sub-box">
          <h3 class="sub-title">五维心理轮廓雷达图</h3>
          <div ref="radarRef" class="chart-box"></div>
        </div>
      </section>

      <!-- 温和解读与调适行动建议清单 -->
      <section class="sub-box" style="margin-top: 18px">
        <h3 class="sub-title">结果温和解读</h3>
        <p class="body-text">{{ report.report_summary }}</p>
        <p class="body-text" style="margin-top: 8px"><strong>核心建议：</strong>{{ report.advice_text }}</p>
      </section>

      <section class="sub-box" style="margin-top: 18px">
        <h3 class="sub-title">可勾选调适行动清单（试着从最小的一步开始）</h3>
        <div class="checklist">
          <el-checkbox v-for="(tip, idx) in report.action_checklist" :key="idx" class="check-item">
            {{ tip }}
          </el-checkbox>
        </div>
      </section>

      <footer class="sheet-footer">
        免责声明：本报告结果仅用于备考阶段心理状态自我觉察与支持性疏导，不能替代正规医疗机构的精神心理诊断或治疗。如需专业支持，请拨打全国统一心理援助热线 12356 / 希望24热线 400-161-9995。
      </footer>
    </div>

    <el-empty v-else-if="!loading" description="未找到该份测评报告" />
  </div>
</template>

<script setup>
/**
 * 考生端【独立测评报告解读与建议】详情页：
 * 支持五维柱状+雷达双图对标、上次得分对比、可勾选行动清单与一键打印/导出 PDF。
 */
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import * as echarts from 'echarts'
import request from '@/utils/request'
import { GLASS_COLORS, gentleWarningText, glassRadar, glassTooltip, glassXAxis, glassYAxis } from '@/utils/chartTheme'

const route = useRoute()
const loading = ref(false)
const report = ref(null)

const barRef = ref(null)
const radarRef = ref(null)
let barChart = null
let radarChart = null

function renderCharts() {
  if (!report.value?.dimensions?.length) return
  const dims = report.value.dimensions

  if (barRef.value) {
    barChart = barChart || echarts.init(barRef.value)
    barChart.setOption({
      backgroundColor: 'transparent',
      tooltip: glassTooltip('axis'),
      grid: { top: 24, left: 40, right: 16, bottom: 28 },
      xAxis: glassXAxis(dims.map((d) => d.name)),
      yAxis: glassYAxis({ max: 100 }),
      series: [
        {
          type: 'bar',
          barWidth: 28,
          data: dims.map((d) => d.score),
          itemStyle: { color: GLASS_COLORS.teal, borderRadius: [8, 8, 0, 0] },
          label: { show: true, position: 'top', color: GLASS_COLORS.axisText },
        },
      ],
    })
  }

  if (radarRef.value) {
    radarChart = radarChart || echarts.init(radarRef.value)
    radarChart.setOption({
      backgroundColor: 'transparent',
      tooltip: glassTooltip('item'),
      radar: glassRadar(dims.map((d) => ({ name: d.name, max: 100 })), '66%', ['50%', '50%']),
      series: [
        {
          type: 'radar',
          data: [
            {
              value: dims.map((d) => d.score),
              name: report.value.scale_code,
              areaStyle: { color: 'rgba(107, 144, 128, 0.22)' },
              lineStyle: { color: GLASS_COLORS.teal, width: 2.2 },
              itemStyle: { color: GLASS_COLORS.teal },
            },
          ],
        },
      ],
    })
  }
}

async function fetchReport() {
  loading.value = true
  try {
    report.value = await request.get(`/student/assessments/${route.params.id}/report`)
    await nextTick()
    renderCharts()
  } finally {
    loading.value = false
  }
}

function printReport() {
  window.print()
}

function formatTime(val) {
  return val ? String(val).replace('T', ' ').slice(0, 19) : '-'
}

function handleResize() {
  barChart?.resize()
  radarChart?.resize()
}

onMounted(() => {
  fetchReport()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  barChart?.dispose()
  radarChart?.dispose()
})
</script>

<style scoped>
.report-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.action-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.report-sheet {
  padding: 28px 32px;
}

.sheet-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  padding-bottom: 18px;
  border-bottom: 1px solid var(--border-soft);
  flex-wrap: wrap;
}

.sheet-tag {
  font-size: 12px;
  color: var(--brand-primary);
  font-weight: 600;
}

.sheet-title {
  margin: 6px 0 6px;
  font-size: 24px;
}

.score-box {
  text-align: right;
}

.score-num {
  font-size: 38px;
  font-weight: 800;
  color: var(--brand-primary);
}

.score-num span {
  font-size: 15px;
  color: var(--text-secondary);
  font-weight: 400;
}

.two-col {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.sub-box {
  padding: 22px 24px;
  border-radius: 22px;
  background: #f8f4ec;
}

.sub-title {
  margin: 0 0 10px;
  font-size: 15px;
  color: var(--brand-primary);
}

.chart-box {
  width: 100%;
  height: 250px;
}

.body-text {
  margin: 0;
  font-size: 14px;
  line-height: 1.75;
}

.checklist {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.check-item {
  white-space: normal;
  height: auto;
  line-height: 1.6;
}

.sheet-footer {
  margin-top: 22px;
  padding-top: 14px;
  border-top: 1px dashed var(--border-soft);
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.6;
}

@media (max-width: 900px) {
  .two-col {
    grid-template-columns: 1fr;
  }
}

/* 打印 / 导出 PDF 样式优化：隐藏外围导航与按钮 */
@media print {
  .no-print {
    display: none !important;
  }

  .report-sheet {
    border: none;
    box-shadow: none;
    padding: 0;
  }
}
</style>
