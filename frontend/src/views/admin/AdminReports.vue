<template>
  <div v-loading="loading" class="reports-grid">
    <!-- 筛选与导出栏（打印时自动隐藏） -->
    <div class="page-card toolbar no-print">
      <div class="filters">
        <el-date-picker
          v-model="dateRange"
          type="daterange"
          value-format="YYYY-MM-DD"
          range-separator="至"
          start-placeholder="开始日期"
          end-placeholder="结束日期"
          style="width: 240px"
        />
        <el-select v-model="filters.exam_type" clearable placeholder="考试类型" style="width: 130px">
          <el-option label="考公" value="civil_service" />
          <el-option label="考研" value="postgraduate" />
        </el-select>
        <el-select v-model="filters.warning_level" clearable placeholder="预警等级" style="width: 140px">
          <el-option label="0 - 正常（绿）" :value="0" />
          <el-option label="1 - 轻度关注（黄）" :value="1" />
          <el-option label="2 - 中度预警（橙）" :value="2" />
          <el-option label="3 - 高危危机（红）" :value="3" />
        </el-select>
        <el-button type="primary" plain @click="fetchReport">生成统计报表</el-button>
      </div>
      <div class="actions">
        <el-button type="success" @click="exportCsv">导出 Excel 兼容 CSV</el-button>
        <el-button type="primary" @click="printPdf">打印 / 导出 PDF 简报</el-button>
      </div>
    </div>

    <!-- 可打印报表主体 -->
    <div v-if="report" class="page-card report-sheet">
      <header class="sheet-head">
        <div>
          <h1 class="sheet-title">考公考研群体心理压力与预警统计分析简报</h1>
          <div class="muted-text">
            生成时间：{{ report.generated_at }}
            ｜ 统计范围：{{ report.filters.start_date }} 至 {{ report.filters.end_date }}
            ｜ 类型：{{ report.filters.exam_type_label }}
            ｜ 等级：{{ report.filters.warning_level_label }}
          </div>
        </div>
      </header>

      <div class="kpi-row">
        <div class="kpi-box"><div class="muted-text">覆盖考生</div><div class="kpi-num">{{ report.kpi.student_count }}</div></div>
        <div class="kpi-box"><div class="muted-text">预警工单总数</div><div class="kpi-num">{{ report.kpi.ticket_count }}</div></div>
        <div class="kpi-box"><div class="muted-text">闭环处置率</div><div class="kpi-num">{{ report.kpi.close_rate }}%</div></div>
        <div class="kpi-box"><div class="muted-text">高危红色工单</div><div class="kpi-num" style="color: #c0392b">{{ report.kpi.high_risk_count }}</div></div>
      </div>

      <div class="summary-box">{{ report.summary_text }}</div>

      <div class="two-col">
        <div>
          <h3 class="sub-title">按预警等级统计</h3>
          <el-table :data="report.by_warning_level" border size="small">
            <el-table-column prop="name" label="预警等级" />
            <el-table-column prop="count" label="工单数" width="90" />
          </el-table>
        </div>
        <div>
          <h3 class="sub-title">按考试类型与备考阶段分布</h3>
          <el-table :data="report.by_exam_stage" border size="small">
            <el-table-column prop="exam_type" label="考试类型" />
            <el-table-column prop="prep_stage" label="备考阶段" />
            <el-table-column prop="count" label="考生数" width="90" />
          </el-table>
        </div>
      </div>

      <h3 class="sub-title" style="margin-top: 18px">脱敏预警工单统计台账</h3>
      <el-table :data="report.ticket_rows" border size="small">
        <el-table-column prop="ticket_no" label="工单编号" width="145" />
        <el-table-column prop="student_masked" label="考生(脱敏)" width="95" />
        <el-table-column prop="exam_type" label="类型" width="70" />
        <el-table-column prop="prep_stage" label="阶段" width="85" />
        <el-table-column prop="warning_label" label="预警等级" width="110" />
        <el-table-column prop="status_label" label="状态" width="80" />
        <el-table-column prop="trigger_score" label="触发分" width="75" />
        <el-table-column prop="created_at" label="创建时间" width="145" />
      </el-table>

      <footer class="sheet-footer">
        隐私合规声明：本导出台账仅保留脱敏姓名与统计特征，绝不含明文手机号、邮箱、心情日记原文或量表作答明细；导出行为已计入系统审计日志。
      </footer>
    </div>
  </div>
</template>

<script setup>
/**
 * 管理端【报表统计与总结导出】：支持 Excel 兼容 UTF-8-SIG CSV 导出与打印优化版 PDF 简报。
 */
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import request, { getStoredToken } from '@/utils/request'

const loading = ref(false)
const report = ref(null)
const dateRange = ref(null)
const filters = reactive({ exam_type: '', warning_level: '' })

function buildParams() {
  const p = {}
  if (dateRange.value?.length === 2) {
    p.start_date = dateRange.value[0]
    p.end_date = dateRange.value[1]
  }
  if (filters.exam_type) p.exam_type = filters.exam_type
  if (filters.warning_level === 0 || filters.warning_level === 1 || filters.warning_level === 2 || filters.warning_level === 3) {
    p.warning_level = filters.warning_level
  }
  return p
}

async function fetchReport() {
  loading.value = true
  try {
    report.value = await request.get('/admin/reports/summary', { params: buildParams() })
  } finally {
    loading.value = false
  }
}

async function exportCsv() {
  const qs = new URLSearchParams(buildParams()).toString()
  const resp = await fetch(`/api/v1/admin/reports/export-csv${qs ? `?${qs}` : ''}`, {
    headers: { Authorization: `Bearer ${getStoredToken()}` },
  })
  if (!resp.ok) {
    ElMessage.error('导出失败，请检查权限或后端服务状态')
    return
  }
  const blob = await resp.blob()
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `心理预警脱敏统计台账_${new Date().toISOString().slice(0, 10)}.csv`
  link.click()
  URL.revokeObjectURL(url)
  ElMessage.success('CSV 统计台账已开始下载（已记审计日志）')
}

function printPdf() {
  window.print()
}

onMounted(fetchReport)
</script>

<style scoped>
.reports-grid {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.toolbar,
.filters,
.actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.toolbar {
  justify-content: space-between;
}

.report-sheet {
  padding: 28px;
}

.sheet-head {
  padding-bottom: 14px;
  border-bottom: 1px solid var(--border-soft);
}

.sheet-title {
  margin: 0 0 6px;
  font-size: 22px;
}

.kpi-row {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin: 16px 0;
}

.kpi-box {
  padding: 18px 20px;
  border-radius: 20px;
  background: #f8f4ec;
  border: none;
}

.kpi-num {
  font-size: 26px;
  font-weight: 800;
  color: var(--brand-primary);
  margin-top: 4px;
}

.summary-box {
  padding: 16px 20px;
  border-radius: 20px;
  background: #eef4f0;
  border: none;
  line-height: 1.8;
  font-size: 14px;
  margin-bottom: 18px;
  color: var(--text-body);
}

.two-col {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.sub-title {
  margin: 0 0 8px;
  font-size: 15px;
  color: var(--brand-primary);
}

.sheet-footer {
  margin-top: 18px;
  padding-top: 12px;
  border-top: 1px dashed var(--border-soft);
  font-size: 12px;
  color: var(--text-secondary);
}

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
