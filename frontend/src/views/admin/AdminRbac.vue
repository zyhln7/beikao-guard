<template>
  <div v-loading="loading" class="rbac-grid">
    <!-- 考生隐私授权分布概览 -->
    <div class="page-card">
      <h2 class="section-title" style="margin-bottom: 6px">考生自主隐私授权分布概览（仅聚合人数）</h2>
      <p class="muted-text" style="margin: 0 0 14px">
        系统严格联动考生端隐私授权设置，确保未获授权的敏感明细不向非授权角色或管理端暴露。
      </p>
      <div class="priv-row">
        <div v-for="item in privacyDist" :key="item.level" class="priv-box">
          <div class="priv-count">{{ item.count }} <span>人</span></div>
          <div class="priv-title">级别 {{ item.level }} · {{ shortLabel(item.level) }}</div>
          <div class="muted-text">{{ item.label }}</div>
        </div>
      </div>
    </div>

    <!-- RBAC 角色与权限矩阵 -->
    <div class="page-card">
      <div class="head-row">
        <div>
          <h2 class="section-title" style="margin-bottom: 4px">RBAC 角色与细粒度权限矩阵管控</h2>
          <p class="muted-text" style="margin: 0">
            修改权限立即写入高敏操作审计日志；系统自动保护管理员核心看板权限以防止误锁死。
          </p>
        </div>
      </div>

      <el-tabs v-model="activeRoleId" style="margin-top: 12px">
        <el-tab-pane v-for="role in roles" :key="role.id" :label="`${role.role_name} (${role.role_code})`" :name="String(role.id)">
          <p class="muted-text" style="margin-top: 0">{{ role.description }}</p>
          <el-checkbox-group v-model="role.permission_ids" class="perm-grid">
            <el-checkbox v-for="perm in permissions" :key="perm.id" :value="perm.id" border class="perm-item">
              <div class="perm-text">
                <strong>{{ perm.perm_name }}</strong>
                <span class="muted-text">{{ perm.module_name }} · {{ perm.perm_code }}</span>
              </div>
            </el-checkbox>
          </el-checkbox-group>
          <div style="margin-top: 16px">
            <el-button type="primary" :loading="saving" @click="saveRolePermissions(role)">
              保存「{{ role.role_name }}」权限配置
            </el-button>
          </div>
        </el-tab-pane>
      </el-tabs>
    </div>
  </div>
</template>

<script setup>
/**
 * 管理端【隐私分级与 RBAC 权限管控】。
 */
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import request from '@/utils/request'

const loading = ref(false)
const saving = ref(false)
const roles = ref([])
const permissions = ref([])
const privacyDist = ref([])
const activeRoleId = ref('')

function shortLabel(lvl) {
  return ['私密', '预警触发可见', '完全授权'][lvl] || '未知'
}

async function fetchMatrix() {
  loading.value = true
  try {
    const data = await request.get('/admin/rbac/matrix')
    roles.value = data.roles || []
    permissions.value = data.permissions || []
    privacyDist.value = data.privacy_distribution || []
    if (!activeRoleId.value && roles.value.length) {
      activeRoleId.value = String(roles.value[0].id)
    }
  } finally {
    loading.value = false
  }
}

async function saveRolePermissions(role) {
  saving.value = true
  try {
    await request.put(`/admin/rbac/roles/${role.id}/permissions`, {
      permission_ids: role.permission_ids,
    })
    ElMessage.success(`角色「${role.role_name}」权限已更新并写入审计日志`)
  } finally {
    saving.value = false
  }
}

onMounted(fetchMatrix)
</script>

<style scoped>
.rbac-grid {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.priv-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}

.priv-box {
  padding: 20px 22px;
  border-radius: 20px;
  background: #f8f4ec;
  border: none;
}

.priv-count {
  font-size: 28px;
  font-weight: 800;
  color: var(--brand-primary);
}

.priv-count span {
  font-size: 13px;
  font-weight: 400;
}

.priv-title {
  font-weight: 600;
  margin: 4px 0;
}

.perm-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.perm-item {
  height: auto;
  padding: 10px 12px;
  margin-right: 0;
}

.perm-text {
  display: flex;
  flex-direction: column;
  line-height: 1.5;
}

@media (max-width: 900px) {
  .priv-row,
  .perm-grid {
    grid-template-columns: 1fr;
  }
}
</style>
