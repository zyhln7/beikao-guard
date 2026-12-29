<template>
  <div v-loading="loading" class="trends-grid">
    <!-- 顶部阶段提醒横幅（去评判化温暖表达） -->
    <div v-if="trendData?.stage_banner" class="page-card banner-card">
      <div>
        <div class="banner-top">
          <span class="risk-badge" :class="`risk-${trendData.stage_banner.level}`">
            当前阶段：{{ trendData.stage_banner.prep_stage_label }} · {{ gentleWarningShort(trendData.stage_banner.level) }}
          </span>
          <span v-if="trendData.stage_banner.consecutive_rise_days >= 2" class="muted-text">
            近 7 天连续上升 <strong>{{ trendData.stage_banner.consecutive_rise_days }}</strong> 天
          </span>
        </div>
        <p class="banner-tip">{{ trendData.stage_banner.risk_tip }}</p>
      </div>

      <el-radio-group v-model="rangeKey" size="small" @change="fetchTrends">
        <el-radio-button value="7d">近 7 天</el-radio-button>
        <el-radio-button value="30d">近 30 天</el-radio-button>
        <el-radio-button value="all">全部备考期</el-radio-button>
      </el-radio-group>
    </div>

    <!-- 平滑渐变压力趋势曲线 -->
    <div class="page-card">
      <h2 class="section-title">压力指数与主观打卡趋势</h2>
      <div v-if="trendData?.series?.length" ref="chartRef" class="chart-box"></div>
      <el-empty v-else description="当前时间范围内暂无压力趋势数据" />
      <div class="threshold-legend">
        <span>预警参考线：</span>
        <span class="risk-badge risk-1">60 分 · 轻度关注</span>
        <span class="risk-badge risk-2">75 分 · 中度预警</span>
        <span class="risk-badge risk-3">85 分 · 高风险</span>
      </div>
    </div>

    <!-- 阶段提醒事件时间轴 -->
    <div class="page-card">
      <h2 class="section-title">阶段预警与关键节点</h2>
      <el-timeline v-if="trendData?.stage_alerts?.length">
        <el-timeline-item
          v-for="(item, idx) in trendData.stage_alerts"
          :key="`${item.date}-${idx}`"
          :timestamp="item.date"
          placement="top"
          :color="levelColor(item.warning_level)"
        >
          <div class="alert-item">
            <div class="alert-head">
              <strong>{{ item.title }}</strong>
              <span class="risk-badge" :class="`risk-${item.warning_level}`">
                {{ gentleWarningShort(item.warning_level, item.warning_label) }}
              </span>
            </div>
            <div class="muted-text">{{ item.detail }}</div>
          </div>
        </el-timeline-item>
      </el-timeline>
      <el-empty v-else description="当前周期内未触发阶段预警" />
    </div>
  </div>
</template>

<script setup>
/**
 * 考生端【压力趋势曲线与阶段提醒】页面（温暖疗愈风）。
 */
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import * as echarts from 'echarts'
import request from '@/utils/request'
import {
  WARM_COLORS,
  gentleWarningShort,
  warmAreaGradient,
  warmTooltip,
  warmXAxis,
  warmYAxis,
} from '@/utils/chartTheme'

const loading = ref(false)
const rangeKey = ref('30d')
const trendData = ref(null)
const chartRef = ref(null)
let chartInstance = null

function levelColor(level) {
  return WARM_COLORS.riskPalette[level] || WARM_COLORS.sage
}

function renderChart() {
  if (!trendData.value?.series?.length || !chartRef.value) return
  chartInstance = chartInstance || echarts.init(chartRef.value)

  const list = trendData.value.series
  const mockPoints = []
  list.forEach((item, idx) => {
    if (item.mock_event) {
      mockPoints.push({
        coord: [idx, item.overall_score ?? item.checkin_stress_pct ?? 50],
        value: `${item.mock_event.subject} ${item.mock_event.score}`,
      })
    }
  })

  chartInstance.setOption(
    {
      backgroundColor: 'transparent',
      tooltip: warmTooltip('axis'),
      legend: { data: ['综合压力指数', '主观打卡折算(×10)'], bottom: 0, textStyle: { color: WARM_COLORS.axisText } },
      grid: { top: 38, left: 42, right: 42, bottom: 50 },
      xAxis: warmXAxis(list.map((i) => i.date.slice(5))),
      yAxis: warmYAxis({ min: 0, max: 100 }),
      series: [
        {
          name: '综合压力指数',
          type: 'line',
          smooth: true,
          connectNulls: true,
          symbolSize: 7,
          data: list.map((i) => i.overall_score),
          lineStyle: { color: WARM_COLORS.sage, width: 3 },
          itemStyle: { color: WARM_COLORS.sage },
          areaStyle: { color: warmAreaGradient(WARM_COLORS.sage, 0.22, 0.01) },
          markLine: {
            symbol: 'none',
            lineStyle: { type: 'dashed', width: 1.2 },
            data: [
              { yAxis: 60, name: '轻度关注', lineStyle: { color: WARM_COLORS.honey }, label: { formatter: '关注 60', color: '#9E711C' } },
              { yAxis: 75, name: '中度预警', lineStyle: { color: WARM_COLORS.apricot }, label: { formatter: '预警 75', color: '#C45318' } },
              { yAxis: 85, name: '高风险', lineStyle: { color: WARM_COLORS.brick }, label: { formatter: '高风险 85', color: '#C0392B' } },
            ],
          },
          markPoint: {
            symbol: 'pin',
            symbolSize: 44,
            itemStyle: { color: WARM_COLORS.clay },
            data: mockPoints,
          },
        },
        {
          name: '主观打卡折算(×10)',
          type: 'line',
          smooth: true,
          connectNulls: true,
          symbolSize: 6,
          data: list.map((i) => i.checkin_stress_pct),
          lineStyle: { color: WARM_COLORS.apricot, width: 2.2, type: 'dashed' },
          itemStyle: { color: WARM_COLORS.apricot },
          areaStyle: { color: warmAreaGradient(WARM_COLORS.apricot, 0.10, 0.0) },
        },
      ],
    },
    true,
  )
}

async function fetchTrends() {
  loading.value = true
  try {
    trendData.value = await request.get('/student/trends', { params: { range: rangeKey.value } })
    await nextTick()
    renderChart()
  } finally {
    loading.value = false
  }
}

function handleResize() {
  chartInstance?.resize()
}

onMounted(() => {
  fetchTrends()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  chartInstance?.dispose()
})
</script>

<style scoped>
.trends-grid {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.banner-card {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 18px;
  flex-wrap: wrap;
  background: linear-gradient(135deg, #fffdf9 0%, #f8f3e9 100%);
}

.banner-top {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.banner-tip {
  margin: 12px 0 0;
  font-size: 14.5px;
  line-height: 1.75;
  color: var(--text-body);
}

.chart-box {
  width: 100%;
  height: 335px;
}

.threshold-legend {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: 14px;
  font-size: 12.5px;
  color: var(--text-secondary);
}

.alert-item {
  padding: 16px 20px;
  border-radius: 20px;
  background: #f8f4ec;
}

.alert-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  margin-bottom: 6px;
  color: var(--text-main);
}
</style>
