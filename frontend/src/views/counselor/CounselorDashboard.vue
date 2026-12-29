<template>
  <div v-loading="loading" class="counselor-wrap">
    <div class="page-card">
      <div class="toolbar">
        <div class="filters">
          <el-select v-model="filters.warning_level" clearable placeholder="预警等级" style="width: 135px" @change="fetchTickets">
            <el-option label="0 - 正常（绿）" :value="0" />
            <el-option label="1 - 轻度关注（黄）" :value="1" />
            <el-option label="2 - 中度预警（橙）" :value="2" />
            <el-option label="3 - 高危危机（红）" :value="3" />
          </el-select>
          <el-select v-model="filters.status" clearable placeholder="工单状态" style="width: 130px" @change="fetchTickets">
            <el-option label="待派发" :value="0" />
            <el-option label="待认领" :value="1" />
            <el-option label="干预中" :value="2" />
            <el-option label="待回访" :value="3" />
            <el-option label="已降级" :value="4" />
            <el-option label="已结案" :value="5" />
            <el-option label="已转介" :value="6" />
          </el-select>
          <el-switch v-if="isCounselor" v-model="filters.only_mine" active-text="仅看我的" @change="fetchTickets" />
        </div>
        <el-button type="primary" plain @click="fetchTickets">刷新队列</el-button>
      </div>

      <el-table :data="tickets" stripe border style="margin-top: 14px">
        <el-table-column prop="ticket_no" label="工单编号" width="150" />
        <el-table-column label="考生（脱敏）" width="130">
          <template #default="{ row }">
            <div><strong>{{ row.student_name_masked }}</strong></div>
            <div class="muted-text">{{ row.student_phone_masked }}</div>
          </template>
        </el-table-column>
        <el-table-column label="预警等级" width="118">
          <template #default="{ row }">
            <span class="risk-badge" :class="`risk-${row.warning_level}`">{{ row.warning_label }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="status_label" label="状态" width="85" />
        <el-table-column prop="counselor_name" label="责任咨询师" width="100" />
        <el-table-column label="隐私授权" width="90">
          <template #default="{ row }">
            <el-tag size="small" :type="row.privacy_level === 0 ? 'info' : row.privacy_level === 1 ? 'warning' : 'success'">
              {{ row.privacy_level === 0 ? '私密' : row.privacy_level === 1 ? '预警可见' : '完全授权' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="trigger_reason" label="触发原因" min-width="190" show-overflow-tooltip />
        <el-table-column prop="diary_preview" label="日记（动态脱敏）" min-width="180" show-overflow-tooltip />
        <el-table-column label="操作" width="250" fixed="right">
          <template #default="{ row }">
            <el-button size="small" link type="primary" @click="openDetail(row)">详情/记录</el-button>
            <el-button
              v-if="isAdmin && row.status < 5"
              size="small"
              link
              type="warning"
              @click="openAssignDialog(row)"
            >
              派单
            </el-button>
            <el-button
              v-if="isCounselor && (row.status === 0 || (row.status === 1 && row.is_assigned_to_me))"
              size="small"
              link
              type="success"
              @click="claimTicket(row)"
            >
              认领
            </el-button>
            <el-button
              v-if="isCounselor && row.status >= 2 && row.status < 5 && row.is_assigned_to_me"
              size="small"
              link
              type="primary"
              @click="openInterventionDialog(row)"
            >
              跟进
            </el-button>
            <el-button
              v-if="isCounselor && row.status < 5 && (row.is_assigned_to_me || row.status === 0)"
              size="small"
              link
              type="danger"
              @click="openCrisisDialog(row)"
            >
              危机上报
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 管理员派单弹窗 -->
    <el-dialog v-model="assignVisible" title="派发预警工单" width="420px">
      <p class="muted-text" style="margin-top: 0">工单：{{ activeTicket?.ticket_no }}（留空则自动负载均衡派发给待办最少咨询师）</p>
      <el-select v-model="selectedCounselorId" clearable placeholder="自动负载均衡派发" style="width: 100%">
        <el-option
          v-for="c in counselors"
          :key="c.id"
          :label="`${c.display_name}（${c.title_specialty}）`"
          :value="c.id"
        />
      </el-select>
      <template #footer>
        <el-button @click="assignVisible = false">取消</el-button>
        <el-button type="primary" @click="submitAssign">确认派单</el-button>
      </template>
    </el-dialog>

    <!-- 脱敏详情与干预记录时间轴抽屉 -->
    <el-drawer v-model="detailVisible" title="工单脱敏详情与干预闭环跟踪" size="600px">
      <template v-if="activeTicket">
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="工单编号">{{ activeTicket.ticket_no }}</el-descriptions-item>
          <el-descriptions-item label="预警等级">{{ activeTicket.warning_label }}</el-descriptions-item>
          <el-descriptions-item label="考生姓名">{{ activeTicket.student_name_masked }}</el-descriptions-item>
          <el-descriptions-item label="联系方式">{{ activeTicket.student_phone_masked }}</el-descriptions-item>
          <el-descriptions-item label="当前状态">{{ activeTicket.status_label }}</el-descriptions-item>
          <el-descriptions-item label="责任咨询师">{{ activeTicket.counselor_name }}</el-descriptions-item>
          <el-descriptions-item label="触发原因" :span="2">{{ activeTicket.trigger_reason }}</el-descriptions-item>
          <el-descriptions-item label="日记（脱敏）" :span="2">{{ activeTicket.diary_preview }}</el-descriptions-item>
          <el-descriptions-item label="作答（脱敏）" :span="2">
            <pre class="json-box">{{ formatJson(activeTicket.assessment_answers_view) }}</pre>
          </el-descriptions-item>
        </el-descriptions>

        <h3 style="margin: 18px 0 10px; font-size: 15px">干预跟进历史时间轴</h3>
        <el-timeline v-if="interventions.length">
          <el-timeline-item
            v-for="item in interventions"
            :key="item.id"
            :timestamp="formatTime(item.created_at)"
            placement="top"
          >
            <div class="tl-card">
              <div class="tl-head">
                <strong>{{ item.intervention_mode_label }} · {{ item.conclusion_label }}</strong>
                <span class="risk-badge" :class="`risk-${item.reassess_level}`">再评估：{{ item.reassess_label }}</span>
              </div>
              <div class="muted-text">{{ item.summary }}</div>
              <div v-if="item.next_followup_at" class="muted-text" style="margin-top: 4px">
                下次回访：{{ formatTime(item.next_followup_at) }}
              </div>
            </div>
          </el-timeline-item>
        </el-timeline>
        <el-empty v-else description="暂无干预跟进记录" />
      </template>
    </el-drawer>

    <!-- 录入干预记录弹窗 -->
    <el-dialog v-model="interveneVisible" title="录入结构化干预跟进记录" width="540px">
      <el-form :model="interveneForm" label-position="top">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="干预方式">
              <el-select v-model="interveneForm.intervention_mode" style="width: 100%">
                <el-option label="电话关爱" value="phone" />
                <el-option label="线上咨询" value="online" />
                <el-option label="线下面谈" value="offline" />
                <el-option label="书面回访" value="followup" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="干预后再评估等级">
              <el-select v-model="interveneForm.reassess_level" style="width: 100%">
                <el-option label="0 - 正常（绿）" :value="0" />
                <el-option label="1 - 轻度关注（黄）" :value="1" />
                <el-option label="2 - 中度预警（橙）" :value="2" />
                <el-option label="3 - 高危危机（红）" :value="3" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="闭环结论动作（按状态机自动流转工单）">
          <el-select v-model="interveneForm.conclusion" style="width: 100%">
            <el-option label="继续跟进（流转至「待回访」）" value="continue" />
            <el-option label="评估降级（流转至「已降级」）" value="downgrade" />
            <el-option label="结案归档（流转至「已结案」终态）" value="close" />
          </el-select>
        </el-form-item>
        <el-form-item label="结构化访谈与干预摘要（必填）">
          <el-input v-model="interveneForm.summary" type="textarea" :rows="3" maxlength="1000" show-word-limit />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="interveneVisible = false">取消</el-button>
        <el-button type="primary" @click="submitIntervention">提交并推进闭环</el-button>
      </template>
    </el-dialog>

    <!-- 一键高危危机上报弹窗 -->
    <el-dialog v-model="crisisVisible" title="一键高危危机上报与转介联动" width="540px">
      <el-alert
        type="error"
        :closable="false"
        show-icon
        style="margin-bottom: 12px"
        title="提交后工单将自动升级为「已转介(6)」终态，并立即通知全部系统管理员审核协同。"
      />
      <el-form :model="crisisForm" label-position="top">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="危机等级">
              <el-select v-model="crisisForm.crisis_level" style="width: 100%">
                <el-option label="3 - 高危紧急" :value="3" />
                <el-option label="2 - 中高度升级" :value="2" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="是否已通知紧急联系人">
              <el-switch v-model="crisisForm.emergency_contact_notified" :active-value="1" :inactive-value="0" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="转介目标机构（如 校医院/市精神卫生中心）">
          <el-input v-model="crisisForm.referral_target" maxlength="200" />
        </el-form-item>
        <el-form-item label="危机研判与上报原因（必填）">
          <el-input v-model="crisisForm.reason_detail" type="textarea" :rows="3" maxlength="1000" />
        </el-form-item>
        <el-form-item label="协同处置说明（选填）">
          <el-input v-model="crisisForm.coordination_note" type="textarea" :rows="2" maxlength="1000" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="crisisVisible = false">取消</el-button>
        <el-button type="danger" @click="submitCrisis">确认上报危机</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/**
 * 咨询师与管理员共用的【预警名单、派单认领、干预跟踪与一键危机上报】工作台。
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '@/utils/request'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const isAdmin = computed(() => authStore.roleCode === 'admin')
const isCounselor = computed(() => authStore.roleCode === 'counselor')

const loading = ref(false)
const tickets = ref([])
const counselors = ref([])
const filters = reactive({ warning_level: '', status: '', only_mine: false })

const activeTicket = ref(null)
const detailVisible = ref(false)
const interventions = ref([])

const assignVisible = ref(false)
const selectedCounselorId = ref(null)

const interveneVisible = ref(false)
const interveneForm = reactive({
  intervention_mode: 'phone',
  reassess_level: 1,
  conclusion: 'continue',
  summary: '',
})

const crisisVisible = ref(false)
const crisisForm = reactive({
  crisis_level: 3,
  emergency_contact_notified: 0,
  referral_target: '',
  reason_detail: '',
  coordination_note: '',
})

async function fetchTickets() {
  loading.value = true
  try {
    const params = {}
    if (filters.warning_level !== '' && filters.warning_level !== null) params.warning_level = filters.warning_level
    if (filters.status !== '' && filters.status !== null) params.status = filters.status
    if (filters.only_mine) params.only_mine = true
    const data = await request.get('/counselor/tickets', { params })
    tickets.value = data.items || []
  } finally {
    loading.value = false
  }
}

async function fetchCounselors() {
  counselors.value = await request.get('/counselor/list')
}

async function openDetail(row) {
  activeTicket.value = row
  detailVisible.value = true
  try {
    const data = await request.get(`/counselor/tickets/${row.id}/interventions`)
    interventions.value = data.items || []
  } catch {
    interventions.value = []
  }
}

function openAssignDialog(row) {
  activeTicket.value = row
  selectedCounselorId.value = null
  assignVisible.value = true
}

async function submitAssign() {
  await request.post(`/counselor/tickets/${activeTicket.value.id}/assign`, {
    counselor_id: selectedCounselorId.value || null,
  })
  ElMessage.success('工单派发成功')
  assignVisible.value = false
  await fetchTickets()
}

async function claimTicket(row) {
  const ok = await ElMessageBox.confirm(`确认认领工单 ${row.ticket_no} 并开始干预吗？`, '认领工单', {
    type: 'info',
  }).catch(() => false)
  if (!ok) return
  await request.post(`/counselor/tickets/${row.id}/claim`)
  ElMessage.success('认领成功，工单已进入「干预中」')
  await fetchTickets()
}

function openInterventionDialog(row) {
  activeTicket.value = row
  Object.assign(interveneForm, {
    intervention_mode: 'phone',
    reassess_level: Math.max(0, row.warning_level - 1),
    conclusion: 'continue',
    summary: '',
  })
  interveneVisible.value = true
}

async function submitIntervention() {
  if (interveneForm.summary.trim().length < 4) {
    ElMessage.warning('请填写至少 4 个字的结构化干预摘要')
    return
  }
  await request.post(`/counselor/tickets/${activeTicket.value.id}/interventions`, interveneForm)
  ElMessage.success('干预记录已保存并推进工单状态')
  interveneVisible.value = false
  await fetchTickets()
}

function openCrisisDialog(row) {
  activeTicket.value = row
  Object.assign(crisisForm, {
    crisis_level: 3,
    emergency_contact_notified: 0,
    referral_target: '',
    reason_detail: '',
    coordination_note: '',
  })
  crisisVisible.value = true
}

async function submitCrisis() {
  if (crisisForm.reason_detail.trim().length < 5) {
    ElMessage.warning('请详细填写危机研判与上报原因')
    return
  }
  await request.post(`/counselor/tickets/${activeTicket.value.id}/crisis-report`, crisisForm)
  ElMessage.success('危机已上报并通知全部系统管理员')
  crisisVisible.value = false
  await fetchTickets()
}

function formatJson(obj) {
  return obj ? JSON.stringify(obj, null, 2) : '暂无作答数据'
}

function formatTime(val) {
  return val ? String(val).replace('T', ' ').slice(0, 16) : ''
}

onMounted(() => {
  fetchTickets()
  if (isAdmin.value) fetchCounselors()
})
</script>

<style scoped>
.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.filters {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.json-box {
  margin: 0;
  font-size: 12px;
  background: #f8f4ec;
  border: none;
  padding: 12px 14px;
  border-radius: 16px;
  max-height: 150px;
  overflow: auto;
  color: var(--text-body);
}

.tl-card {
  padding: 14px 18px;
  border-radius: 18px;
  background: #f8f4ec;
  border: none;
}

.tl-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}
</style>
