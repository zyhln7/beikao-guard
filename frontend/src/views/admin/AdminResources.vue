<template>
  <div v-loading="loading" class="admin-res">
    <div class="page-card">
      <div class="toolbar">
        <div class="filters">
          <el-input v-model="filters.keyword" placeholder="搜索资源标题或分类" clearable style="width: 210px" @keyup.enter="fetchResources" />
          <el-select v-model="filters.resource_type" clearable placeholder="资源类型" style="width: 135px" @change="fetchResources">
            <el-option label="放松音频" value="audio" />
            <el-option label="疏导文章" value="article" />
            <el-option label="交互练习" value="exercise" />
            <el-option label="援助热线" value="hotline" />
          </el-select>
          <el-button plain @click="fetchResources">筛选</el-button>
        </div>
        <div class="actions">
          <el-button type="success" plain @click="pushVisible = true">精准推送疏导消息</el-button>
          <el-button type="primary" @click="openForm(null)">新增资源 / 课程</el-button>
        </div>
      </div>

      <el-table :data="resources" stripe border style="margin-top: 14px">
        <el-table-column prop="title" label="标题" min-width="200" />
        <el-table-column prop="resource_type_label" label="类型" width="100" />
        <el-table-column prop="category" label="分类" width="95" />
        <el-table-column prop="duration_minutes" label="时长(分)" width="85" />
        <el-table-column prop="view_count" label="使用次数" width="85" />
        <el-table-column label="绑定标签" min-width="170">
          <template #default="{ row }">
            <el-tag v-for="code in row.bind_tags" :key="code" size="small" type="info" style="margin-right: 4px">
              {{ code }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="上架状态" width="90">
          <template #default="{ row }">
            <el-switch :model-value="row.is_published === 1" @change="(val) => togglePublish(row, val ? 1 : 0)" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="115" fixed="right">
          <template #default="{ row }">
            <el-button size="small" link type="primary" @click="openForm(row)">编辑</el-button>
            <el-button size="small" link type="danger" @click="removeItem(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 新增/编辑资源弹窗 -->
    <el-dialog v-model="formVisible" :title="editingId ? '编辑资源内容' : '新增干预资源 / 课程'" width="600px">
      <el-form :model="form" label-position="top">
        <el-form-item label="资源标题">
          <el-input v-model="form.title" maxlength="150" />
        </el-form-item>
        <el-row :gutter="12">
          <el-col :span="8">
            <el-form-item label="类型">
              <el-select v-model="form.resource_type" style="width: 100%">
                <el-option label="放松音频" value="audio" />
                <el-option label="疏导文章" value="article" />
                <el-option label="交互练习" value="exercise" />
                <el-option label="援助热线" value="hotline" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="分类名称">
              <el-input v-model="form.category" placeholder="如 正念呼吸" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="建议时长(分)">
              <el-input-number v-model="form.duration_minutes" :min="0" :max="180" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="内容简介">
          <el-input v-model="form.summary" type="textarea" :rows="2" maxlength="500" />
        </el-form-item>
        <el-form-item label="图文正文或步骤说明">
          <el-input v-model="form.content" type="textarea" :rows="4" maxlength="5000" />
        </el-form-item>
        <el-form-item label="绑定画像标签（用于考生端精准置顶推荐）">
          <el-select v-model="form.bind_tags" multiple style="width: 100%" placeholder="选择关联画像标签">
            <el-option v-for="t in tagOptions" :key="t.tag_code" :label="`${t.tag_name} (${t.tag_code})`" :value="t.tag_code" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" @click="submitForm">保存</el-button>
      </template>
    </el-dialog>

    <!-- 精准推送消息弹窗 -->
    <el-dialog v-model="pushVisible" title="按压力标签或人群精准推送疏导消息" width="520px">
      <el-form :model="pushForm" label-position="top">
        <el-form-item label="目标推送人群">
          <el-radio-group v-model="pushForm.target_scope">
            <el-radio value="warning_students">有关注/预警信号考生</el-radio>
            <el-radio value="by_tag">按画像标签</el-radio>
            <el-radio value="all_students">全体考生</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="pushForm.target_scope === 'by_tag'" label="选择目标标签">
          <el-select v-model="pushForm.tag_name" style="width: 100%">
            <el-option v-for="t in tagOptions" :key="t.tag_name" :label="t.tag_name" :value="t.tag_name" />
          </el-select>
        </el-form-item>
        <el-form-item label="消息标题">
          <el-input v-model="pushForm.title" placeholder="如 考前 4-7-8 呼吸练习推荐" maxlength="120" />
        </el-form-item>
        <el-form-item label="温和关怀推送正文">
          <el-input v-model="pushForm.content" type="textarea" :rows="3" maxlength="500" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="pushVisible = false">取消</el-button>
        <el-button type="primary" @click="submitPush">确认推送</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/**
 * 管理端【干预资源与课程内容管理】及【疏导内容精准推送】。
 */
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '@/utils/request'

const loading = ref(false)
const resources = ref([])
const tagOptions = ref([])
const filters = reactive({ keyword: '', resource_type: '' })

const formVisible = ref(false)
const editingId = ref(null)
const form = reactive({
  title: '',
  resource_type: 'article',
  category: '正念呼吸',
  summary: '',
  content: '',
  media_url: '',
  duration_minutes: 5,
  bind_tags: [],
  is_published: 1,
})

const pushVisible = ref(false)
const pushForm = reactive({
  target_scope: 'warning_students',
  tag_name: '',
  title: '',
  content: '',
  msg_type: 'push_article',
})

async function fetchResources() {
  loading.value = true
  try {
    const params = {}
    if (filters.keyword) params.keyword = filters.keyword
    if (filters.resource_type) params.resource_type = filters.resource_type
    const data = await request.get('/admin/resources', { params })
    resources.value = data.items || []
  } finally {
    loading.value = false
  }
}

async function fetchTags() {
  const data = await request.get('/admin/tags')
  tagOptions.value = data.items || []
}

function openForm(row) {
  editingId.value = row ? row.id : null
  if (row) {
    Object.assign(form, {
      title: row.title,
      resource_type: row.resource_type,
      category: row.category,
      summary: row.summary,
      content: row.content,
      media_url: row.media_url,
      duration_minutes: row.duration_minutes,
      bind_tags: [...(row.bind_tags || [])],
      is_published: row.is_published,
    })
  } else {
    Object.assign(form, {
      title: '',
      resource_type: 'article',
      category: '正念呼吸',
      summary: '',
      content: '',
      media_url: '',
      duration_minutes: 5,
      bind_tags: [],
      is_published: 1,
    })
  }
  formVisible.value = true
}

async function submitForm() {
  if (!form.title.trim()) {
    ElMessage.warning('请填写资源标题')
    return
  }
  if (editingId.value) {
    await request.put(`/admin/resources/${editingId.value}`, form)
    ElMessage.success('资源内容已更新')
  } else {
    await request.post('/admin/resources', form)
    ElMessage.success('资源内容已创建')
  }
  formVisible.value = false
  await fetchResources()
}

async function togglePublish(row, target) {
  await request.patch(`/admin/resources/${row.id}/publish`, null, { params: { is_published: target } })
  ElMessage.success(target === 1 ? '已上架' : '已下架')
  await fetchResources()
}

async function removeItem(row) {
  const ok = await ElMessageBox.confirm(`确认删除资源「${row.title}」吗？`, '确认删除', { type: 'warning' }).catch(() => false)
  if (!ok) return
  await request.delete(`/admin/resources/${row.id}`)
  ElMessage.success('资源已删除')
  await fetchResources()
}

async function submitPush() {
  if (!pushForm.title.trim() || !pushForm.content.trim()) {
    ElMessage.warning('请填写消息标题与正文')
    return
  }
  const data = await request.post('/admin/messages/push', pushForm)
  ElMessage.success(`推送成功，共送达 ${data.recipient_count} 位考生`)
  pushVisible.value = false
}

onMounted(() => {
  fetchResources()
  fetchTags()
})
</script>

<style scoped>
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
</style>
