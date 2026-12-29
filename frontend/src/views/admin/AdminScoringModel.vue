<template>
  <div v-loading="loading" class="model-grid">
    <div class="two-col">
      <!-- 左侧：五维权重与融合比例配置 -->
      <div class="page-card">
        <div class="head-row">
          <h2 class="section-title" style="margin: 0">五维压力画像评分模型配置</h2>
          <el-tag :type="weightSumOk ? 'success' : 'danger'" effect="light">
            五维权重合计：{{ (weightSum * 100).toFixed(0) }}%
          </el-tag>
        </div>

        <el-form :model="form" label-position="top" style="margin-top: 14px">
          <el-form-item label="模型名称">
            <el-input v-model="form.model_name" maxlength="100" />
          </el-form-item>

          <div class="weight-row" v-for="item in WEIGHT_FIELDS" :key="item.key">
            <div class="weight-label">
              <span>{{ item.label }}</span>
              <span class="muted-text">{{ item.tip }}</span>
            </div>
            <el-slider
              v-model="form[item.key]"
              :min="0"
              :max="0.6"
              :step="0.05"
              style="flex: 1"
            />
            <span class="weight-val">{{ (form[item.key] * 100).toFixed(0) }}%</span>
          </div>

          <el-divider content-position="left">主客观数据融合比例</el-divider>

          <el-row :gutter="14">
            <el-col :span="12">
              <el-form-item label="主观量表指标占比">
                <el-input-number
                  v-model="form.scale_blend_ratio"
                  :min="0"
                  :max="1"
                  :step="0.05"
                  style="width: 100%"
                  @change="syncBlend('scale')"
                />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="客观打卡/作息/模考占比">
                <el-input-number
                  v-model="form.behavior_blend_ratio"
                  :min="0"
                  :max="1"
                  :step="0.05"
                  style="width: 100%"
                  @change="syncBlend('behavior')"
                />
              </el-form-item>
            </el-col>
          </el-row>

          <el-form-item label="计算公式说明">
            <el-input v-model="form.formula_note" type="textarea" :rows="3" maxlength="500" />
          </el-form-item>

          <el-button type="primary" :loading="saving" :disabled="!weightSumOk" @click="saveModel">
            保存模型权重（立即生效并记审计）
          </el-button>
        </el-form>
      </div>

      <!-- 右侧：在线试算沙盒 -->
      <div class="page-card">
        <h2 class="section-title">评分与预警在线试算沙盒</h2>
        <p class="muted-text" style="margin: 0 0 12px">
          调节模拟五维得分与异常天数，实时预览当前生效权重下的综合压力指数与分级预警判定结果（适合答辩演示）。
        </p>

        <div class="sim-row" v-for="item in SIM_FIELDS" :key="item.key">
          <span class="sim-label">{{ item.label }}</span>
          <el-slider v-model="sim[item.key]" :min="0" :max="100" style="flex: 1" />
          <span class="sim-num">{{ sim[item.key] }}</span>
        </div>

        <el-row :gutter="12" style="margin-top: 10px">
          <el-col :span="8">
            <div class="muted-text">连续上升天数</div>
            <el-input-number v-model="sim.consecutive_rise_days" :min="0" :max="14" size="small" style="width: 100%" />
          </el-col>
          <el-col :span="8">
            <div class="muted-text">睡眠异常天数</div>
            <el-input-number v-model="sim.sleep_abnormal_days" :min="0" :max="14" size="small" style="width: 100%" />
          </el-col>
          <el-col :span="8">
            <div class="muted-text">危机筛查命中</div>
            <el-switch v-model="sim.crisis_triggered" />
          </el-col>
        </el-row>

        <div style="margin-top: 14px">
          <el-button type="primary" plain :loading="simLoading" @click="runSimulate">执行在线试算</el-button>
        </div>

        <div v-if="simResult" class="sim-result">
          <div class="sim-result-head">
            <div class="sim-score">{{ simResult.overall_score }} <span>分</span></div>
            <div>
              <span class="risk-badge" :class="`risk-${simResult.warning_level}`">
                {{ simResult.warning_label }} · {{ simResult.rule_name }}
              </span>
              <div class="muted-text" style="margin-top: 4px">{{ simResult.reason }}</div>
            </div>
          </div>
          <div class="muted-text"><strong>自动联动动作：</strong>{{ simResult.auto_action }}</div>
          <div class="muted-text" style="margin-top: 4px"><strong>温和关怀文案：</strong>{{ simResult.care_message }}</div>
        </div>
      </div>
    </div>

    <!-- 底部：已配置量表常模解读区间总览 -->
    <div class="page-card">
      <div class="head-row">
        <h2 class="section-title" style="margin: 0">测评量表常模规则概览</h2>
        <el-button size="small" type="primary" link @click="$router.push('/admin/scales')">
          前往量表库编辑常模区间 →
        </el-button>
      </div>
      <el-table :data="scaleNorms" stripe style="margin-top: 12px">
        <el-table-column prop="scale_code" label="量表编码" width="110" />
        <el-table-column prop="scale_name" label="量表名称" min-width="200" />
        <el-table-column prop="version" label="版本" width="75" />
        <el-table-column label="常模分段规则" min-width="380">
          <template #default="{ row }">
            <span
              v-for="norm in row.norms"
              :key="norm.level_name"
              class="risk-badge"
              :class="`risk-${norm.warning_level}`"
              style="margin: 2px 6px 2px 0"
            >
              {{ norm.level_name }}（{{ norm.range }}分）
            </span>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup>
/**
 * 管理端【评分模型与测评规则配置】：五维权重维护、主客观融合比例与交互式在线试算沙盒。
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import request from '@/utils/request'

const WEIGHT_FIELDS = [
  { key: 'weight_load', label: '学业负荷', tip: '正向压力指标' },
  { key: 'weight_time', label: '时间焦虑', tip: '正向压力指标' },
  { key: 'weight_efficacy', label: '自我效能', tip: '逆向指标(100-原值)' },
  { key: 'weight_soma', label: '躯体症状', tip: '正向压力指标' },
  { key: 'weight_support', label: '社会支持', tip: '逆向指标(100-原值)' },
]

const SIM_FIELDS = [
  { key: 'dim_academic_load', label: '学业负荷' },
  { key: 'dim_time_anxiety', label: '时间焦虑' },
  { key: 'dim_self_efficacy', label: '自我效能' },
  { key: 'dim_somatic_symptom', label: '躯体症状' },
  { key: 'dim_social_support', label: '社会支持' },
]

const loading = ref(false)
const saving = ref(false)
const simLoading = ref(false)
const scaleNorms = ref([])
const simResult = ref(null)

const form = reactive({
  model_name: '',
  weight_load: 0.25,
  weight_time: 0.25,
  weight_efficacy: 0.2,
  weight_soma: 0.15,
  weight_support: 0.15,
  scale_blend_ratio: 0.55,
  behavior_blend_ratio: 0.45,
  formula_note: '',
})

const sim = reactive({
  dim_academic_load: 78,
  dim_time_anxiety: 82,
  dim_self_efficacy: 36,
  dim_somatic_symptom: 70,
  dim_social_support: 42,
  consecutive_rise_days: 3,
  sleep_abnormal_days: 2,
  crisis_triggered: false,
})

const weightSum = computed(
  () =>
    form.weight_load +
    form.weight_time +
    form.weight_efficacy +
    form.weight_soma +
    form.weight_support,
)
const weightSumOk = computed(() => Math.abs(weightSum.value - 1.0) <= 0.01)

function syncBlend(source) {
  if (source === 'scale') {
    form.behavior_blend_ratio = Number((1 - form.scale_blend_ratio).toFixed(2))
  } else {
    form.scale_blend_ratio = Number((1 - form.behavior_blend_ratio).toFixed(2))
  }
}

async function fetchModel() {
  loading.value = true
  try {
    const data = await request.get('/admin/scoring-model')
    Object.assign(form, data.model)
    scaleNorms.value = data.scale_norms || []
  } finally {
    loading.value = false
  }
}

async function saveModel() {
  if (!weightSumOk.value) {
    ElMessage.warning('五维权重之和必须等于 100%')
    return
  }
  saving.value = true
  try {
    await request.put('/admin/scoring-model', { ...form })
    ElMessage.success('评分模型权重已更新生效')
    await runSimulate()
  } finally {
    saving.value = false
  }
}

async function runSimulate() {
  simLoading.value = true
  try {
    simResult.value = await request.post('/admin/scoring-model/simulate', { ...sim })
  } finally {
    simLoading.value = false
  }
}

onMounted(async () => {
  await fetchModel()
  await runSimulate()
})
</script>

<style scoped>
.model-grid {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.two-col {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}

.head-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.weight-row,
.sim-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 10px;
}

.weight-label {
  width: 126px;
  display: flex;
  flex-direction: column;
  font-size: 13px;
}

.weight-val,
.sim-num {
  width: 44px;
  text-align: right;
  font-weight: 600;
  color: var(--brand-primary);
}

.sim-label {
  width: 72px;
  font-size: 13px;
}

.sim-result {
  margin-top: 16px;
  padding: 18px 20px;
  border-radius: 20px;
  background: #f8f4ec;
  border: none;
}

.sim-result-head {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-bottom: 10px;
}

.sim-score {
  font-size: 32px;
  font-weight: 800;
  color: var(--brand-primary);
}

.sim-score span {
  font-size: 13px;
  font-weight: 400;
}

@media (max-width: 980px) {
  .two-col {
    grid-template-columns: 1fr;
  }
}
</style>
