<template>
  <div v-loading="loading" class="dashboard-board">
    <!-- 顶部标题与隐私声明条 -->
    <div class="page-card board-head">
      <div>
        <h2 class="section-title" style="margin-bottom: 4px">群体心理态势聚合看板（6 合 1 治理视图）</h2>
        <p class="muted-text" style="margin: 0">
          {{ board?.privacy_notice || '严格仅输出脱敏聚合统计，绝不包含任何个体姓名、联系方式、日记原文或量表作答明细。' }}
        </p>
      </div>
      <div class="head-actions">
        <el-button plain @click="fetchBoard">刷新数据</el-button>
        <el-button type="primary" @click="$router.push('/admin/reports')">导出统计报表</el-button>
      </div>
    </div>

    <!-- 1. 核心 KPI 卡片组 -->
    <div class="kpi-row">
      <div class="page-card kpi-card">
        <div class="muted-text">在册考生总数（考公 / 考研）</div>
        <div class="kpi-value">{{ board?.kpi?.total_students ?? 0 }}</div>
        <div class="muted-text">{{ board?.kpi?.civil_count ?? 0 }} 人 / {{ board?.kpi?.post_count ?? 0 }} 人</div>
      </div>
      <div class="page-card kpi-card">
        <div class="muted-text">群体平均综合压力指数</div>
        <div class="kpi-value">{{ board?.kpi?.avg_overall_score ?? 0 }}</div>
        <div class="muted-text">满分 100（越高负荷越重）</div>
      </div>
      <div class="page-card kpi-card">
        <div class="muted-text">累计预警工单 / 闭环处置率</div>
        <div class="kpi-value">{{ board?.kpi?.total_tickets ?? 0 }}</div>
        <div class="muted-text">处置率 {{ board?.kpi?.handle_rate ?? 0 }}%</div>
      </div>
      <div class="page-card kpi-card alert-kpi">
        <div class="muted-text">高危红色未闭环工单</div>
        <div class="kpi-value" style="color: #c0392b">{{ board?.kpi?.high_risk_open ?? 0 }}</div>
        <div class="muted-text">需优先协调关注与转介</div>
      </div>
    </div>

    <!-- 2 & 3. 四级预警环形分布 + 工单闭环处置率仪表盘 -->
    <div class="two-col">
      <div class="page-card">
        <h3 class="section-title">四级心理预警分布</h3>
        <div ref="pieRef" class="chart-box"></div>
      </div>
      <div class="page-card">
        <h3 class="section-title">预警工单闭环处置率仪表盘</h3>
        <div ref="gaugeRef" class="chart-box"></div>
      </div>
    </div>

    <!-- 4 & 5. 考公 vs 考研五维均值雷达对比 + 高发画像标签排行 -->
    <div class="two-col">
      <div class="page-card">
        <div class="sub-head">
          <h3 class="section-title" style="margin: 0">考公 vs 考研五维压力均值对比</h3>
          <span class="muted-text">
            考公均值 {{ board?.exam_radar?.civil_avg ?? 0 }} ｜ 考研均值 {{ board?.exam_radar?.post_avg ?? 0 }}
          </span>
        </div>
        <div ref="radarRef" class="chart-box"></div>
      </div>
      <div class="page-card">
        <h3 class="section-title">高发压力画像标签排行（Top 10）</h3>
        <div v-if="board?.top_tags?.length" ref="tagRef" class="chart-box"></div>
        <el-empty v-else description="暂无画像标签命中数据" />
      </div>
    </div>

    <!-- 6. 近 14 天群体平均压力与新增预警工单趋势演变 -->
    <div class="page-card">
      <h3 class="section-title">近 14 天群体压力均值与新增预警工单演变</h3>
      <div ref="trendRef" class="chart-box" style="height: 290px"></div>
    </div>
  </div>
</template>

<script setup>
/**
 * 管理端【6 合 1 群体心理态势看板】：浅色高清晰主题，适配答辩投屏与打印汇报。
 */
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import * as echarts from 'echarts'
import request from '@/utils/request'
import { WARM_COLORS, warmAreaGradient, warmRadar, warmTooltip, warmXAxis, warmYAxis } from '@/utils/chartTheme'

const loading = ref(false)
const board = ref(null)

const pieRef = ref(null)
const gaugeRef = ref(null)
const radarRef = ref(null)
const tagRef = ref(null)
const trendRef = ref(null)
const charts = []

const LEVEL_COLORS = WARM_COLORS.riskPalette

function clearCharts() {
  while (charts.length) {
    charts.pop().dispose()
  }
}

function renderAll() {
  if (!board.value) return
  clearCharts()

  if (pieRef.value) {
    const c = echarts.init(pieRef.value)
    c.setOption({
      backgroundColor: 'transparent',
      tooltip: warmTooltip('item', { formatter: '{b}: {c} 人 ({d}%)' }),
      legend: { bottom: 0, textStyle: { color: WARM_COLORS.axisText } },
      series: [
        {
          type: 'pie',
          radius: ['48%', '72%'],
          center: ['50%', '45%'],
          itemStyle: { borderRadius: 10, borderColor: '#fffdf9', borderWidth: 3 },
          data: board.value.warning_distribution.map((i) => ({
            name: i.name,
            value: i.value,
            itemStyle: { color: LEVEL_COLORS[i.level] || WARM_COLORS.sage },
          })),
        },
      ],
    })
    charts.push(c)
  }

  if (gaugeRef.value) {
    const c = echarts.init(gaugeRef.value)
    c.setOption({
      backgroundColor: 'transparent',
      series: [
        {
          type: 'gauge',
          startAngle: 205,
          endAngle: -25,
          min: 0,
          max: 100,
          progress: { show: true, width: 16, roundCap: true, itemStyle: { color: WARM_COLORS.sage } },
          axisLine: { roundCap: true, lineStyle: { width: 16, color: [[1, '#EFE9DE']] } },
          pointer: { show: false },
          axisTick: { show: false },
          splitLine: { show: false },
          axisLabel: { show: false },
          detail: {
            valueAnimation: true,
            formatter: '{value}%',
            fontSize: 36,
            fontWeight: 600,
            color: '#3F3A36',
            offsetCenter: [0, '6%'],
          },
          data: [{ value: board.value.kpi.handle_rate || 0, name: '闭环处置率' }],
          title: { offsetCenter: [0, '38%'], fontSize: 13, color: WARM_COLORS.axisText },
        },
      ],
    })
    charts.push(c)
  }

  if (radarRef.value) {
    const c = echarts.init(radarRef.value)
    const r = board.value.exam_radar
    c.setOption({
      backgroundColor: 'transparent',
      tooltip: warmTooltip('item'),
      legend: { bottom: 0, data: ['考公群体', '考研群体'], textStyle: { color: WARM_COLORS.axisText } },
      radar: warmRadar(r.indicators.map((name) => ({ name, max: 100 })), '62%', ['50%', '46%']),
      series: [
        {
          type: 'radar',
          data: [
            {
              name: '考公群体',
              value: r.civil_service,
              lineStyle: { color: WARM_COLORS.sage, width: 2.3 },
              areaStyle: { color: 'rgba(107, 144, 128, 0.18)' },
              itemStyle: { color: WARM_COLORS.sage },
            },
            {
              name: '考研群体',
              value: r.postgraduate,
              lineStyle: { color: WARM_COLORS.apricot, width: 2.3 },
              areaStyle: { color: 'rgba(221, 161, 126, 0.20)' },
              itemStyle: { color: WARM_COLORS.apricot },
            },
          ],
        },
      ],
    })
    charts.push(c)
  }

  if (tagRef.value && board.value.top_tags?.length) {
    const c = echarts.init(tagRef.value)
    const sorted = [...board.value.top_tags].reverse()
    c.setOption({
      backgroundColor: 'transparent',
      tooltip: warmTooltip('axis'),
      grid: { top: 12, left: 112, right: 28, bottom: 20 },
      xAxis: warmYAxis({ minInterval: 1 }),
      yAxis: {
        type: 'category',
        data: sorted.map((t) => t.name),
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: WARM_COLORS.labelText, fontSize: 12 },
      },
      series: [
        {
          type: 'bar',
          barWidth: 14,
          data: sorted.map((t) => t.count),
          itemStyle: { color: WARM_COLORS.sageSoft, borderRadius: [0, 10, 10, 0] },
          label: { show: true, position: 'right', color: WARM_COLORS.axisText },
        },
      ],
    })
    charts.push(c)
  }

  if (trendRef.value) {
    const c = echarts.init(trendRef.value)
    const list = board.value.trend_14d || []
    c.setOption({
      backgroundColor: 'transparent',
      tooltip: warmTooltip('axis'),
      legend: { data: ['群体平均压力指数', '新增预警工单数'], bottom: 0, textStyle: { color: WARM_COLORS.axisText } },
      grid: { top: 24, left: 42, right: 42, bottom: 44 },
      xAxis: warmXAxis(list.map((i) => i.date.slice(5))),
      yAxis: [
        warmYAxis({ name: '压力分', min: 0, max: 100 }),
        warmYAxis({ name: '工单数', minInterval: 1, splitLine: { show: false } }),
      ],
      series: [
        {
          name: '群体平均压力指数',
          type: 'line',
          smooth: true,
          symbolSize: 7,
          data: list.map((i) => i.avg_overall || null),
          connectNulls: true,
          lineStyle: { color: WARM_COLORS.sage, width: 2.6 },
          itemStyle: { color: WARM_COLORS.sage },
          areaStyle: { color: warmAreaGradient(WARM_COLORS.sage, 0.22, 0.01) },
        },
        {
          name: '新增预警工单数',
          type: 'bar',
          yAxisIndex: 1,
          barMaxWidth: 20,
          data: list.map((i) => i.new_tickets),
          itemStyle: { color: 'rgba(221, 161, 126, 0.72)', borderRadius: [8, 8, 0, 0] },
        },
      ],
    })
    charts.push(c)
  }
}

async function fetchBoard() {
  loading.value = true
  try {
    board.value = await request.get('/admin/dashboard/full')
    await nextTick()
    renderAll()
  } finally {
    loading.value = false
  }
}

function handleResize() {
  charts.forEach((c) => c.resize())
}

onMounted(() => {
  fetchBoard()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  clearCharts()
})
</script>

<style scoped>
.dashboard-board {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.board-head,
.sub-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.head-actions {
  display: flex;
  gap: 8px;
}

.kpi-row {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

.kpi-value {
  font-size: 32px;
  font-weight: 700;
  letter-spacing: -0.03em;
  color: var(--text-main);
  margin: 8px 0 4px;
  font-variant-numeric: tabular-nums;
}

.alert-kpi {
  background: #faf0ed;
  border: none;
}

.two-col {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}

.chart-box {
  width: 100%;
  height: 270px;
}

@media (max-width: 980px) {
  .kpi-row,
  .two-col {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .kpi-row,
  .two-col {
    grid-template-columns: 1fr;
  }
}
</style>
