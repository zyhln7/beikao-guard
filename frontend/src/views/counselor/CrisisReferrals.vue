<template>
  <div v-loading="loading" class="referral-wrap">
    <div class="page-card">
      <div class="head-row">
        <div>
          <h2 class="section-title" style="margin-bottom: 4px">高危危机事件上报与转介协同处置台</h2>
          <p class="muted-text" style="margin: 0">
            咨询师上报危机后自动推送告警至全部系统管理员，双方持续更新协同状态直至解除危机。
          </p>
        </div>
        <el-button type="primary" plain @click="fetchReferrals">刷新列表</el-button>
      </div>

      <el-table :data="items" stripe border style="margin-top: 14px">
        <el-table-column prop="ticket_no" label="关联工单" width="150" />
        <el-table-column label="考生（脱敏）" width="130">
          <template #default="{ row }">
            <div><strong>{{ row.student_name_masked }}</strong></div>
            <div class="muted-text">{{ row.student_phone_masked }}</div>
          </template>
        </el-table-column>
        <el-table-column prop="emergency_contact_masked" label="紧急联系人" width="160" />
        <el-table-column label="危机等级" width="110">
          <template #default="{ row }">
            <span class="risk-badge" :class="`risk-${row.crisis_level}`">{{ row.crisis_level_label }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="referral_status_label" label="处置状态" width="110" />
        <el-table-column prop="referral_target" label="转介机构" min-width="150" />
        <el-table-column prop="reason_detail" label="上报原因" min-width="190" show-overflow-tooltip />
        <el-table-column label="操作" width="120" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="primary" link @click="openUpdate(row)">更新协同</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <el-dialog v-model="dialogVisible" title="更新危机转介协同处置进度" width="520px">
      <el-form :model="form" label-position="top">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="当前处置状态">
              <el-select v-model="form.referral_status" style="width: 100%">
                <el-option label="0 - 待上级审核" :value="0" />
                <el-option label="1 - 协同处置中" :value="1" />
                <el-option label="2 - 已完成转介" :value="2" />
                <el-option label="3 - 已解除危机" :value="3" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="已通知紧急联系人">
              <el-switch v-model="form.emergency_contact_notified" :active-value="1" :inactive-value="0" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="转介目标单位 / 机构">
          <el-input v-model="form.referral_target" maxlength="200" />
        </el-form-item>
        <el-form-item label="多方协同处置跟踪记录">
          <el-input v-model="form.coordination_note" type="textarea" :rows="3" maxlength="1000" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitUpdate">保存进度</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/**
 * 咨询师与管理员共用的【危机事件上报与转介联动】协同页面。
 */
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import request from '@/utils/request'

const loading = ref(false)
const items = ref([])
const dialogVisible = ref(false)
const activeId = ref(null)

const form = reactive({
  referral_status: 1,
  emergency_contact_notified: 0,
  referral_target: '',
  coordination_note: '',
})

async function fetchReferrals() {
  loading.value = true
  try {
    const data = await request.get('/crisis-referrals')
    items.value = data.items || []
  } finally {
    loading.value = false
  }
}

function openUpdate(row) {
  activeId.value = row.id
  Object.assign(form, {
    referral_status: row.referral_status,
    emergency_contact_notified: row.emergency_contact_notified,
    referral_target: row.referral_target || '',
    coordination_note: row.coordination_note || '',
  })
  dialogVisible.value = true
}

async function submitUpdate() {
  await request.put(`/crisis-referrals/${activeId.value}`, form)
  ElMessage.success('协同处置进度已更新')
  dialogVisible.value = false
  await fetchReferrals()
}

onMounted(fetchReferrals)
</script>

<style scoped>
.head-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
</style>
