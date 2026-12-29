/**
 * ECharts 温暖疗愈风（Warm Paper / Sanctuary）统一主题与工具函数。
 * 特点：透明背景融入暖白纸感卡片、平滑曲线 + 低透明暖色渐变填充、淡暖灰虚线网格、温润无压迫配色。
 */
import * as echarts from 'echarts'

export const WARM_COLORS = {
  sage: '#5D8A7B',
  sageSoft: '#7BA193',
  moss: '#7E9A94',
  apricot: '#E66E2E',
  honey: '#D9A441',
  brick: '#C0392B',
  clay: '#B79A82',
  gridLine: 'rgba(142, 133, 123, 0.16)',
  axisText: '#8E857B',
  labelText: '#5C554E',
  radarSplit: ['rgba(243, 239, 230, 0.52)', 'rgba(255, 253, 249, 0.22)'],
  riskPalette: ['#5D8A7B', '#D9A441', '#E66E2E', '#C0392B'],
}

/** 兼容旧引用的颜色映射（全量指向温暖疗愈色板） */
export const GLASS_COLORS = {
  teal: WARM_COLORS.sage,
  sage: WARM_COLORS.sageSoft,
  sky: WARM_COLORS.moss,
  amber: WARM_COLORS.honey,
  coral: WARM_COLORS.apricot,
  rose: WARM_COLORS.brick,
  lavender: WARM_COLORS.clay,
  gridLine: WARM_COLORS.gridLine,
  axisText: WARM_COLORS.axisText,
  radarSplit: WARM_COLORS.radarSplit,
  riskPalette: WARM_COLORS.riskPalette,
}

/** 构建柔和的竖向透明度渐变（用于折线图面积填充） */
export function warmAreaGradient(hexColor, topAlpha = 0.24, bottomAlpha = 0.01) {
  const clean = hexColor.replace('#', '')
  const r = parseInt(clean.slice(0, 2), 16)
  const g = parseInt(clean.slice(2, 4), 16)
  const b = parseInt(clean.slice(4, 6), 16)
  return new echarts.graphic.LinearGradient(0, 0, 0, 1, [
    { offset: 0, color: `rgba(${r}, ${g}, ${b}, ${topAlpha})` },
    { offset: 1, color: `rgba(${r}, ${g}, ${b}, ${bottomAlpha})` },
  ])
}

/** 统一温润暖白 Tooltip 配置 */
export function warmTooltip(trigger = 'axis', extra = {}) {
  return {
    trigger,
    backgroundColor: '#FFFDF9',
    borderColor: '#ECE6DD',
    borderWidth: 1,
    padding: [11, 15],
    textStyle: {
      color: '#5C554E',
      fontSize: 12.5,
      lineHeight: 20,
      fontFamily: '-apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif',
    },
    extraCssText:
      'border-radius: 16px; box-shadow: 0 10px 28px rgba(74, 65, 55, 0.10);',
    ...extra,
  }
}

/** 极简透明无粗边框 X 轴 */
export function warmXAxis(data) {
  return {
    type: 'category',
    data,
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: { color: WARM_COLORS.axisText, fontSize: 12, margin: 14 },
  }
}

/** 极简淡暖灰虚线 Y 轴 */
export function warmYAxis(extra = {}) {
  return {
    type: 'value',
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: { color: WARM_COLORS.axisText, fontSize: 11.5 },
    splitLine: { lineStyle: { color: WARM_COLORS.gridLine, type: 'dashed' } },
    nameTextStyle: { color: WARM_COLORS.axisText, fontSize: 11.5 },
    ...extra,
  }
}

/** 极淡暖灰虚线雷达坐标系 */
export function warmRadar(indicators, radius = '64%', center = ['50%', '46%']) {
  return {
    indicator: indicators,
    radius,
    center,
    axisName: { color: WARM_COLORS.labelText, fontSize: 12.5, fontWeight: 500 },
    axisLine: { lineStyle: { color: 'rgba(142, 133, 123, 0.18)', type: 'dashed' } },
    splitLine: { lineStyle: { color: 'rgba(142, 133, 123, 0.22)', type: 'dashed' } },
    splitArea: { areaStyle: { color: WARM_COLORS.radarSplit } },
  }
}

/** 兼容旧函数名导出 */
export const glassTooltip = warmTooltip
export const glassXAxis = warmXAxis
export const glassYAxis = warmYAxis
export const glassRadar = warmRadar

/** 面向考生端的自然客观状态表达（仅前端展示，不改动后端数据字段） */
export function gentleWarningText(level, fallback = '状态平稳') {
  if (level === 0) return '状态平稳'
  if (level === 1) return '轻度关注'
  if (level === 2) return '压力偏高，建议调整节奏'
  if (level === 3) return '压力较高，建议及时联系支持'
  return fallback
}

/** 面向考生端的简短状态标签 */
export function gentleWarningShort(level, fallback = '平稳') {
  if (level === 0) return '平稳'
  if (level === 1) return '轻度关注'
  if (level === 2) return '中度预警'
  if (level === 3) return '高风险提醒'
  return fallback
}
