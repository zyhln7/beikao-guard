<template>
  <div v-loading="loading" class="dashboard-grid">
    <!-- 顶部温暖问候卡片、当前情绪状态与轻盈按钮 -->
    <div class="page-card welcome-banner">
      <div class="welcome-main">
        <div class="welcome-title">
          {{ user?.nickname || user?.real_name_masked }}，当前压力概览
        </div>
        <div class="muted-text" style="margin-top: 8px">
          备考类型：<strong>{{ user?.exam_type_label || '待设置' }}</strong>
          <span class="meta-dot">·</span>
          当前阶段：<strong>{{ user?.prep_stage_label || '待设置' }}</strong>
          <span class="meta-dot">·</span>
          目标日期：<strong>{{ user?.target_exam_date || '暂未填写' }}</strong>
        </div>
        <div v-if="profileData?.latest" class="tag-row">
          <span class="risk-badge" :class="`risk-${profileData.latest.warning_level}`">
            {{ gentleWarningText(profileData.latest.warning_level, profileData.latest.warning_label) }} · 压力指数 {{ profileData.latest.overall_score }}
          </span>
          <el-tooltip
            v-for="tag in profileData.latest.tag_details"
            :key="tag.name"
            :content="`${tag.category_label}：${tag.description}`"
            placement="top"
          >
            <el-tag size="small" :type="tagElType(tag.risk_hint_level)" effect="light" round>
              {{ tag.name }}
            </el-tag>
          </el-tooltip>
        </div>
      </div>

      <div class="banner-actions">
        <el-button type="primary" :loading="recomputing" @click="handleRecompute">
          重新生成画像
        </el-button>
        <el-button plain @click="$router.push('/student/checkins')">返回压力打卡</el-button>
        <el-button plain @click="$router.push('/student/trends')">查看压力趋势</el-button>
      </div>
    </div>

    <el-alert
      v-if="profileData?.hotline_tip"
      type="error"
      :closable="false"
      show-icon
      title="高风险支持提示"
      :description="profileData.hotline_tip"
    />

    <!-- 中间两栏：ECharts 暖纸虚线五维雷达图 + 维度拆解与建议 -->
    <div class="two-col">
      <div class="page-card">
        <div class="card-head">
          <h2 class="section-title" style="margin: 0">五维压力画像</h2>
          <el-tag v-if="profileData?.previous" size="small" type="info">
            已叠加 {{ profileData.previous.snapshot_date }}
          </el-tag>
        </div>
        <div v-if="profileData?.latest" ref="radarRef" class="chart-box"></div>
        <el-empty v-else description="暂无画像快照，完成量表测评或打卡后可点击重新生成" />
        <p v-if="profileData?.latest?.summary_note" class="muted-text" style="margin: 12px 0 0">
          {{ profileData.latest.summary_note }}
        </p>
      </div>

      <div class="page-card">
        <h2 class="section-title">维度得分与建议</h2>
        <div v-if="profileData?.latest" class="dim-bars">
          <div v-for="dim in profileData.latest.dimensions" :key="dim.key" class="dim-bar-item">
            <div class="dim-bar-head">
              <span>{{ dim.name }}</span>
              <strong>{{ dim.value.toFixed(1) }}</strong>
            </div>
            <el-progress
              :percentage="Math.min(100, Math.round(dim.value))"
              :stroke-width="9"
              :show-text="false"
              :color="dimColor(dim)"
            />
          </div>
        </div>
        <div v-if="profileData?.suggestions?.length" class="tips-box">
          <div class="tips-title">调适建议</div>
          <ul class="tips-list">
            <li v-for="(tip, idx) in profileData.suggestions" :key="idx">{{ tip }}</li>
          </ul>
        </div>
      </div>
    </div>

    <!-- 底部两栏：近 7 天平滑渐变趋势 + 消息提醒 -->
    <div class="two-col">
      <div class="page-card">
        <div class="card-head">
          <h2 class="section-title" style="margin: 0">近 7 天压力与精力变化</h2>
          <el-button size="small" type="primary" link @click="$router.push('/student/trends')">
            查看完整趋势 →
          </el-button>
        </div>
        <div v-if="overview?.checkin_trend?.length" ref="trendRef" class="chart-box"></div>
        <el-empty v-else description="暂无近 7 天打卡记录" />
      </div>

      <div class="page-card">
        <h2 class="section-title">消息提醒</h2>
        <div v-if="overview?.messages?.length" class="msg-list">
          <div v-for="msg in overview.messages" :key="msg.id" class="msg-item">
            <div class="msg-title">
              {{ msg.title }}
              <el-tag v-if="!msg.is_read" size="small" type="warning">未读</el-tag>
            </div>
            <div class="muted-text">{{ msg.content }}</div>
          </div>
        </div>
        <el-empty v-else description="暂无消息" />
      </div>
    </div>
  </div>
</template>

<script setup>
/**
 * 考生端【个人压力画像与多维展示】总览页（温暖疗愈风 · 去评判化表达）。
 */
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import * as echarts from 'echarts'
import { ElMessage } from 'element-plus'
import request from '@/utils/request'
import { useAuthStore } from '@/stores/auth'
import {
  WARM_COLORS,
  gentleWarningText,
  warmAreaGradient,
  warmRadar,
  warmTooltip,
  warmXAxis,
  warmYAxis,
} from '@/utils/chartTheme'

const authStore = useAuthStore()
const user = computed(() => authStore.user)

const loading = ref(false)
const recomputing = ref(false)
const overview = ref(null)
const profileData = ref(null)

const radarRef = ref(null)
const trendRef = ref(null)
let radarChart = null
let trendChart = null

function tagElType(level) {
  if (level >= 3) return 'danger'
  if (level === 2) return 'warning'
  if (level === 1) return 'primary'
  return 'success'
}

function dimColor(dim) {
  const positiveGood = dim.key === 'dim_self_efficacy' || dim.key === 'dim_social_support'
  if (positiveGood) {
    return dim.value >= 60 ? '#5D8A7B' : dim.value >= 40 ? '#D9A441' : '#C0392B'
  }
  return dim.value >= 85 ? '#C0392B' : dim.value >= 75 ? '#E66E2E' : dim.value >= 60 ? '#D9A441' : '#5D8A7B'
}

function renderCharts() {
  if (profileData.value?.latest && radarRef.value) {
    radarChart = radarChart || echarts.init(radarRef.value)
    const latest = profileData.value.latest
    const previous = profileData.value.previous
    const seriesData = [
      {
        value: latest.dimensions.map((d) => d.value),
        name: `当前快照（${latest.snapshot_date}）`,
        areaStyle: { color: 'rgba(107, 144, 128, 0.22)' },
        lineStyle: { color: WARM_COLORS.sage, width: 2.5 },
        itemStyle: { color: WARM_COLORS.sage },
      },
    ]
    if (previous) {
      seriesData.push({
        value: previous.dimensions.map((d) => d.value),
        name: `上次快照（${previous.snapshot_date}）`,
        areaStyle: { color: 'rgba(221, 161, 126, 0.14)' },
        lineStyle: { color: WARM_COLORS.apricot, width: 2, type: 'dashed' },
        itemStyle: { color: WARM_COLORS.apricot },
      })
    }

    radarChart.setOption(
      {
        backgroundColor: 'transparent',
        tooltip: warmTooltip('item'),
        legend: { bottom: 0, textStyle: { color: WARM_COLORS.axisText, fontSize: 12 } },
        radar: warmRadar(
          latest.dimensions.map((d) => ({ name: d.name, max: 100 })),
          '64%',
          ['50%', '45%'],
        ),
        series: [{ type: 'radar', data: seriesData }],
      },
      true,
    )
  }

  if (overview.value?.checkin_trend?.length && trendRef.value) {
    trendChart = trendChart || echarts.init(trendRef.value)
    const list = overview.value.checkin_trend
    trendChart.setOption({
      backgroundColor: 'transparent',
      tooltip: warmTooltip('axis'),
      legend: { data: ['主观压力分', '精力动力指数'], bottom: 0, textStyle: { color: WARM_COLORS.axisText } },
      grid: { top: 24, left: 36, right: 18, bottom: 48 },
      xAxis: warmXAxis(list.map((i) => i.date.slice(5))),
      yAxis: warmYAxis({ min: 0, max: 10 }),
      series: [
        {
          name: '主观压力分',
          type: 'line',
          smooth: true,
          symbolSize: 7,
          data: list.map((i) => i.stress_score),
          lineStyle: { color: WARM_COLORS.apricot, width: 2.6 },
          itemStyle: { color: WARM_COLORS.apricot },
          areaStyle: { color: warmAreaGradient(WARM_COLORS.apricot, 0.22, 0.01) },
        },
        {
          name: '精力动力指数',
          type: 'line',
          smooth: true,
          symbolSize: 7,
          data: list.map((i) => i.energy_score),
          lineStyle: { color: WARM_COLORS.sage, width: 2.6 },
          itemStyle: { color: WARM_COLORS.sage },
          areaStyle: { color: warmAreaGradient(WARM_COLORS.sage, 0.20, 0.01) },
        },
      ],
    })
  }
}

async function fetchAll() {
  loading.value = true
  try {
    const [ov, pf] = await Promise.all([
      request.get('/demo/student/overview'),
      request.get('/student/profile'),
    ])
    overview.value = ov
    profileData.value = pf
    await nextTick()
    renderCharts()
  } finally {
    loading.value = false
  }
}

async function handleRecompute() {
  recomputing.value = true
  try {
    await request.post('/student/profile/recompute')
    ElMessage.success('压力画像已更新')
    await fetchAll()
  } finally {
    recomputing.value = false
  }
}

function handleResize() {
  radarChart?.resize()
  trendChart?.resize()
}

onMounted(() => {
  fetchAll()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  radarChart?.dispose()
  trendChart?.dispose()
})
</script>

<style scoped>
.dashboard-grid {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.welcome-banner {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 20px;
  flex-wrap: wrap;
  background: linear-gradient(135deg, #fffdf9 0%, #f8f2e8 100%);
}

.welcome-main {
  min-width: 260px;
}

.warm-eyebrow {
  display: inline-block;
  padding: 4px 13px;
  border-radius: 999px;
  background: rgba(232, 201, 138, 0.24);
  color: #9e7430;
  font-size: 12.5px;
  font-weight: 500;
  margin-bottom: 10px;
}

.card-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}

.welcome-title {
  font-size: 22px;
  font-weight: 600;
  line-height: 1.5;
  letter-spacing: 0.01em;
  color: var(--text-main);
}

.meta-dot {
  margin: 0 8px;
  color: var(--text-tertiary);
}

.tag-row {
  margin-top: 14px;
  display: flex;
  flex-wrap: wrap;
  gap: 9px;
  align-items: center;
}

.banner-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.two-col {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 24px;
}

.chart-box {
  width: 100%;
  height: 300px;
}

.dim-bars {
  display: flex;
  flex-direction: column;
  gap: 15px;
}

.dim-bar-head {
  display: flex;
  justify-content: space-between;
  font-size: 13.5px;
  color: var(--text-body);
  margin-bottom: 6px;
  font-variant-numeric: tabular-nums;
}

.dim-bar-head strong {
  color: var(--text-main);
  font-weight: 600;
}

.tips-box {
  margin-top: 22px;
  padding: 18px 20px;
  border-radius: 20px;
  background: #f8f3ea;
}

.tips-title {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--warm-sage-deep);
  margin-bottom: 8px;
}

.tips-list {
  margin: 0;
  padding-left: 18px;
  font-size: 13.5px;
  line-height: 1.8;
  color: var(--text-body);
}

.msg-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.msg-item {
  padding: 16px 18px;
  border-radius: 20px;
  background: #f8f4ec;
}

.msg-title {
  font-size: 14.5px;
  font-weight: 600;
  color: var(--text-main);
  margin-bottom: 5px;
  display: flex;
  align-items: center;
  gap: 8px;
}

@media (max-width: 960px) {
  .two-col {
    grid-template-columns: 1fr;
  }
}
</style>
