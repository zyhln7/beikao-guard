<template>
  <div v-loading="loading" class="sched-grid">
    <!-- 排班管理 -->
    <div class="page-card">
      <div class="head-row">
        <div>
          <h2 class="section-title" style="margin-bottom: 4px">我的排班可预约时段</h2>
          <p class="muted-text" style="margin: 0">系统严格拦截同日时间段重叠排班，有人预约的时段禁止直接删除。</p>
        </div>
        <el-button type="primary" @click="createVisible = true">新增排班时段</el-button>
      </div>

      <el-table :data="schedules" stripe border style="margin-top: 14px">
        <el-table-column prop="schedule_date" label="日期" width="115" />
        <el-table-column label="时间段" width="130">
          <template #default="{ row }">{{ row.start_time }} - {{ row.end_time }}</template>
        </el-table-column>
        <el-table-column prop="consult_mode_label" label="方式" width="90" />
        <el-table-column prop="location" label="地点 / 说明" min-width="180" />
        <el-table-column label="已约 / 上限" width="105">
          <template #default="{ row }">{{ row.booked_count }} / {{ row.max_quota }}</template>
        </el-table-column>
        <el-table-column prop="status_label" label="状态" width="90" />
        <el-table-column label="操作" width="150">
          <template #default="{ row }">
            <el-button size="small" link type="primary" @click="toggleStatus(row)">
              {{ row.status === 0 ? '恢复开放' : '关闭' }}
            </el-button>
            <el-button
              size="small"
              link
              type="danger"
              :disabled="row.booked_count > 0"
              @click="deleteSchedule(row)"
            >
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 预约申请调度 -->
    <div class="page-card">
      <h2 class="section-title">考生预约申请与调度</h2>
      <el-table :data="appointments" stripe border>
        <el-table-column prop="student_name_masked" label="考生（脱敏）" width="110" />
        <el-table-column label="预约时间" width="190">
          <template #default="{ row }">{{ row.schedule_date }} {{ row.time_slot }}</template>
        </el-table-column>
        <el-table-column prop="consult_mode_label" label="方式" width="90" />
        <el-table-column prop="status_label" label="状态" width="85" />
        <el-table-column prop="student_note" label="预约简述（脱敏保护）" min-width="200" show-overflow-tooltip />
        <el-table-column label="操作" width="190" fixed="right">
          <template #default="{ row }">
            <el-button v-if="row.status === 0" size="small" link type="success" @click="confirmAppt(row)">确认</el-button>
            <el-button v-if="row.status === 1" size="small" link type="primary" @click="completeAppt(row)">完成</el-button>
            <el-button v-if="row.status <= 1" size="small" link type="danger" @click="cancelAppt(row)">取消</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <el-dialog v-model="createVisible" title="新增排班时段" width="460px">
      <el-form :model="form" label-position="top">
        <el-form-item label="排班日期">
          <el-date-picker v-model="form.schedule_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="开始时间 (HH:mm)">
              <el-input v-model="form.start_time" placeholder="09:30" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="结束时间 (HH:mm)">
              <el-input v-model="form.end_time" placeholder="10:30" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="咨询方式">
              <el-select v-model="form.consult_mode" style="width: 100%">
                <el-option label="线上咨询" value="online" />
                <el-option label="线下面谈" value="offline" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="名额上限">
              <el-input-number v-model="form.max_quota" :min="1" :max="10" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="地点或线上说明">
          <el-input v-model="form.location" placeholder="如 心理健康中心 203 室" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" @click="submitCreate">保存排班</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/**
 * 咨询师端【排班与预约调度】页面。
 */
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '@/utils/request'

const loading = ref(false)
const schedules = ref([])
const appointments = ref([])
const createVisible = ref(false)

const form = reactive({
  schedule_date: new Date().toISOString().slice(0, 10),
  start_time: '09:30',
  end_time: '10:30',
  consult_mode: 'offline',
  location: '大学生心理健康中心 203 室',
  max_quota: 1,
})

async function fetchAll() {
  loading.value = true
  try {
    const [sData, aData] = await Promise.all([
      request.get('/schedules'),
      request.get('/appointments'),
    ])
    schedules.value = sData.items || []
    appointments.value = aData.items || []
  } finally {
    loading.value = false
  }
}

async function submitCreate() {
  await request.post('/schedules', form)
  ElMessage.success('排班时段已创建')
  createVisible.value = false
  await fetchAll()
}

async function toggleStatus(row) {
  const next = row.status === 0 ? 1 : 0
  await request.patch(`/schedules/${row.id}/status`, { status: next })
  ElMessage.success('排班状态已更新')
  await fetchAll()
}

async function deleteSchedule(row) {
  const ok = await ElMessageBox.confirm('确认删除该空闲排班时段吗？', '确认删除', { type: 'warning' }).catch(() => false)
  if (!ok) return
  await request.delete(`/schedules/${row.id}`)
  ElMessage.success('已删除排班')
  await fetchAll()
}

async function confirmAppt(row) {
  await request.post(`/appointments/${row.id}/confirm`)
  ElMessage.success('已确认并通知考生')
  await fetchAll()
}

async function completeAppt(row) {
  await request.post(`/appointments/${row.id}/complete`)
  ElMessage.success('已标记完成')
  await fetchAll()
}

async function cancelAppt(row) {
  const ok = await ElMessageBox.confirm('确认取消该预约并释放时段名额吗？', '取消预约', { type: 'warning' }).catch(() => false)
  if (!ok) return
  await request.post(`/appointments/${row.id}/cancel`, { reason: '咨询师时段调整取消' })
  ElMessage.success('已取消并释放名额')
  await fetchAll()
}

onMounted(fetchAll)
</script>

<style scoped>
.sched-grid {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.head-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
</style>
