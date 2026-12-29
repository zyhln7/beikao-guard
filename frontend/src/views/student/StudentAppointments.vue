<template>
  <div v-loading="loading" class="appt-grid">
    <!-- 开放排班列表 -->
    <div class="page-card">
      <div class="head-row">
        <div>
          <h2 class="section-title" style="margin-bottom: 4px">可预约心理咨询时段</h2>
          <p class="muted-text" style="margin: 0">防冲突规则：同一时段不可重复预约，每人每日限约 1 次；如需调整可使用“改期”自动释放原名额。</p>
        </div>
        <el-button plain @click="fetchAll">刷新时段</el-button>
      </div>

      <el-table v-if="schedules.length" :data="schedules" stripe border style="margin-top: 14px">
        <el-table-column prop="schedule_date" label="日期" width="115" />
        <el-table-column label="时间段" width="130">
          <template #default="{ row }">{{ row.start_time }} - {{ row.end_time }}</template>
        </el-table-column>
        <el-table-column prop="counselor_name" label="咨询师" width="100" />
        <el-table-column prop="title_specialty" label="擅长方向" min-width="190" />
        <el-table-column prop="consult_mode_label" label="方式" width="90" />
        <el-table-column prop="location" label="地点 / 说明" min-width="160" />
        <el-table-column label="剩余名额" width="90">
          <template #default="{ row }">{{ row.remaining_quota }} / {{ row.max_quota }}</template>
        </el-table-column>
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button
              size="small"
              type="primary"
              :disabled="row.remaining_quota <= 0"
              @click="openBookDialog(row)"
            >
              预约
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-else description="当前暂无开放的可预约时段，请稍后刷新" />
    </div>

    <!-- 我的预约记录 -->
    <div class="page-card">
      <h2 class="section-title">我的心理咨询预约</h2>
      <el-table v-if="appointments.length" :data="appointments" stripe border>
        <el-table-column label="预约时间" width="190">
          <template #default="{ row }">{{ row.schedule_date }} {{ row.time_slot }}</template>
        </el-table-column>
        <el-table-column prop="counselor_name" label="咨询师" width="100" />
        <el-table-column prop="consult_mode_label" label="方式" width="90" />
        <el-table-column prop="location" label="地点" min-width="150" />
        <el-table-column prop="status_label" label="状态" width="90" />
        <el-table-column prop="student_note" label="我的简述" min-width="160" show-overflow-tooltip />
        <el-table-column label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <el-button v-if="row.status <= 1" size="small" link type="primary" @click="openReschedule(row)">改期</el-button>
            <el-button v-if="row.status <= 1" size="small" link type="danger" @click="cancelAppt(row)">取消</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-else description="暂无预约记录" />
    </div>

    <!-- 预约弹窗 -->
    <el-dialog v-model="bookVisible" title="提交心理咨询预约" width="460px">
      <p v-if="activeSched" class="muted-text" style="margin-top: 0">
        {{ activeSched.schedule_date }} {{ activeSched.start_time }}-{{ activeSched.end_time }} ｜ {{ activeSched.counselor_name }}（{{ activeSched.consult_mode_label }}）
      </p>
      <el-input
        v-model="bookNote"
        type="textarea"
        :rows="3"
        placeholder="选填：想聊的困扰（如考前失眠、模考焦虑），系统会按您的隐私授权脱敏保护"
        maxlength="500"
      />
      <template #footer>
        <el-button @click="bookVisible = false">取消</el-button>
        <el-button type="primary" @click="submitBook">确认提交</el-button>
      </template>
    </el-dialog>

    <!-- 改期弹窗 -->
    <el-dialog v-model="rescheduleVisible" title="改期至其他开放时段" width="460px">
      <el-select v-model="newScheduleId" placeholder="请选择新的开放时段" style="width: 100%">
        <el-option
          v-for="s in openAlternatives"
          :key="s.id"
          :label="`${s.schedule_date} ${s.start_time}-${s.end_time} | ${s.counselor_name} (余${s.remaining_quota})`"
          :value="s.id"
        />
      </el-select>
      <template #footer>
        <el-button @click="rescheduleVisible = false">取消</el-button>
        <el-button type="primary" :disabled="!newScheduleId" @click="submitReschedule">确认改期</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/**
 * 考生端【心理咨询预约与改期/取消】。
 */
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '@/utils/request'

const loading = ref(false)
const schedules = ref([])
const appointments = ref([])

const bookVisible = ref(false)
const activeSched = ref(null)
const bookNote = ref('')

const rescheduleVisible = ref(false)
const activeAppt = ref(null)
const newScheduleId = ref(null)

const openAlternatives = computed(() =>
  schedules.value.filter(
    (s) => s.remaining_quota > 0 && (!activeAppt.value || s.id !== activeAppt.value.schedule_id),
  ),
)

async function fetchAll() {
  loading.value = true
  try {
    const [sData, aData] = await Promise.all([
      request.get('/schedules', { params: { only_open: true } }),
      request.get('/appointments'),
    ])
    schedules.value = sData.items || []
    appointments.value = aData.items || []
  } finally {
    loading.value = false
  }
}

function openBookDialog(row) {
  activeSched.value = row
  bookNote.value = ''
  bookVisible.value = true
}

async function submitBook() {
  await request.post('/appointments', {
    schedule_id: activeSched.value.id,
    student_note: bookNote.value || null,
  })
  ElMessage.success('预约申请已提交，请等待咨询师确认')
  bookVisible.value = false
  await fetchAll()
}

function openReschedule(row) {
  activeAppt.value = row
  newScheduleId.value = null
  rescheduleVisible.value = true
}

async function submitReschedule() {
  await request.post(`/appointments/${activeAppt.value.id}/reschedule`, {
    new_schedule_id: newScheduleId.value,
    reason: '考生自助改期',
  })
  ElMessage.success('改期成功，原名额已自动释放')
  rescheduleVisible.value = false
  await fetchAll()
}

async function cancelAppt(row) {
  const ok = await ElMessageBox.confirm('确认取消该次咨询预约吗？取消后时段名额会自动释放。', '取消预约', {
    type: 'warning',
  }).catch(() => false)
  if (!ok) return
  await request.post(`/appointments/${row.id}/cancel`, { reason: '考生主动取消' })
  ElMessage.success('已取消并释放时段名额')
  await fetchAll()
}

onMounted(fetchAll)
</script>

<style scoped>
.appt-grid {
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
