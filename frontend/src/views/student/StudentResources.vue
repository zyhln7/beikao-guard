<template>
  <div v-loading="loading" class="resources-grid">
    <!-- 顶部：可点击交互式 4-7-8 呼吸引导器（含悬停浮起、3D鼠标跟随光泽、按压回弹与暂停续练） -->
    <div class="page-card breath-card">
      <div class="breath-left">
        <span class="tag-chip">4-7-8 呼吸练习 · 离线可用</span>
        <h2 class="section-title" style="margin: 12px 0 8px">腹式呼吸节奏训练</h2>
        <p class="muted-text" style="margin: 0 0 16px">
          吸气 4 秒 → 屏息 7 秒 → 呼气 8 秒，共 4 轮（约 76 秒）。可直接点击右侧圆球或下方按钮开始、暂停与继续。
        </p>
        <div class="breath-controls">
          <el-button
            :type="breathState === 'running' ? 'warning' : 'primary'"
            :plain="breathState === 'running'"
            @click="toggleBreathing"
          >
            {{ primaryBtnText }}
          </el-button>
          <el-button
            v-if="breathState === 'running' || breathState === 'paused'"
            plain
            @click="resetBreathing"
          >
            重置
          </el-button>
          <span class="muted-text cycle-text">
            已完成 <strong>{{ breathCycle }}</strong> / {{ TOTAL_CYCLES }} 轮
            <template v-if="breathState === 'paused'"> · 已暂停</template>
          </span>
        </div>
      </div>

      <div
        ref="stageRef"
        class="breath-stage"
        @mousemove="onStageMouseMove"
        @mouseleave="onStageMouseLeave"
      >
        <!-- 外层柔光扩散光环 -->
        <div class="breath-halo" :class="[breathVisualClass, { paused: breathState === 'paused' }]"></div>

        <!-- 第 1 层：rAF 驱动的 3D 鼠标微视差 / 倾斜 -->
        <div ref="tiltRef" class="breath-orb-tilt">
          <!-- 第 2 层：呼吸节奏缩放（4s 吸气 / 7s 屏息脉动 / 8s 呼气） -->
          <div
            class="breath-orb-scale"
            :class="[breathVisualClass, { paused: breathState === 'paused' }]"
            :style="{ transitionDuration: orbTransitionDuration }"
          >
            <!-- 第 3 层：真正可点击按钮（悬停浮起 + 按压回弹 + 光泽跟随） -->
            <button
              type="button"
              class="breath-orb-press"
              :class="[breathVisualClass, { paused: breathState === 'paused' }]"
              :aria-label="orbAriaLabel"
              @click="toggleBreathing"
            >
              <span class="orb-glare" aria-hidden="true"></span>
              <span class="orb-content">
                <span class="breath-phase-label">{{ orbMainText }}</span>
                <span class="breath-sub-label">{{ orbSubText }}</span>
              </span>
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- 背景纯音乐播放器（原生 HTML5 <audio> 加载本地音频，默认音量 30%，支持无缝循环与淡入淡出） -->
    <audio
      ref="audioRef"
      :src="currentTrack.src"
      loop
      preload="metadata"
      @loadedmetadata="onAudioMetadata"
      @timeupdate="onAudioTimeUpdate"
      @error="onAudioError"
    />

    <div class="page-card audio-card">
      <div class="audio-main-row">
        <!-- 左侧：标题、播放状态与两首纯音乐胶囊切换 -->
        <div class="audio-left">
          <div class="wave-bars" :class="{ playing: audioPlaying }" aria-hidden="true">
            <span></span><span></span><span></span>
          </div>
          <div class="audio-meta">
            <div class="audio-title-row">
              <h3 class="section-title audio-heading">背景纯音乐</h3>
              <span class="audio-status" :class="{ active: audioPlaying }">{{ audioStatusText }}</span>
              <span v-if="audioDuration > 0" class="audio-time">{{ formattedCurrent }} / {{ formattedDuration }}</span>
            </div>
            <div class="track-pills" role="tablist" aria-label="选择背景纯音乐">
              <button
                v-for="track in AUDIO_TRACKS"
                :key="track.key"
                type="button"
                role="tab"
                :aria-selected="selectedTrackKey === track.key"
                class="track-pill"
                :class="{ active: selectedTrackKey === track.key }"
                @click="chooseTrack(track.key)"
              >
                {{ track.label }}
              </button>
            </div>
          </div>
        </div>

        <!-- 右侧：播放/暂停 + 静音 + 音量滑块 -->
        <div class="audio-right">
          <button
            type="button"
            class="play-btn"
            :class="{ playing: audioPlaying }"
            :aria-label="audioPlaying ? '暂停播放' : '开始播放'"
            @click="toggleAudioPlayback"
          >
            <el-icon :size="18">
              <VideoPause v-if="audioPlaying" />
              <VideoPlay v-else />
            </el-icon>
            <span>{{ audioPlaying ? '暂停' : '播放' }}</span>
          </button>

          <div class="vol-wrap">
            <button
              type="button"
              class="mute-btn"
              :class="{ muted: audioMuted || audioVolumePct === 0 }"
              :aria-label="audioMuted ? '取消静音' : '静音'"
              :title="audioMuted ? '取消静音' : '静音'"
              @click="toggleMute"
            >
              <!-- 简洁线性喇叭图标，静音态带斜杠 -->
              <svg v-if="audioMuted || audioVolumePct === 0" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M11 5L6 9H2v6h4l5 4V5z" />
                <line x1="22" y1="9" x2="16" y2="15" />
                <line x1="16" y1="9" x2="22" y2="15" />
              </svg>
              <svg v-else viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M11 5L6 9H2v6h4l5 4V5z" />
                <path d="M15.54 8.46a5 5 0 0 1 0 7.07" />
                <path d="M19.07 4.93a10 10 0 0 1 0 14.14" />
              </svg>
            </button>
            <el-slider
              v-model="audioVolumePct"
              :min="0"
              :max="100"
              :show-tooltip="false"
              class="vol-slider"
              @input="onVolumeChange"
            />
            <span class="vol-num">{{ audioMuted ? '0%' : `${audioVolumePct}%` }}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- 中部：分类筛选与推荐资源卡片 -->
    <div class="page-card">
      <div class="toolbar">
        <div>
          <h2 class="section-title" style="margin: 0">自助调适课程与资源</h2>
          <div v-if="matchedTags.length" class="muted-text" style="margin-top: 4px">
            已按当前画像标签推荐：
            <el-tag v-for="t in matchedTags" :key="t" size="small" type="success" effect="light" style="margin-right: 4px">
              {{ t }}
            </el-tag>
          </div>
        </div>
        <el-radio-group v-model="filterType" size="small" @change="fetchResources">
          <el-radio-button value="">全部</el-radio-button>
          <el-radio-button value="audio">放松音频</el-radio-button>
          <el-radio-button value="exercise">交互练习</el-radio-button>
          <el-radio-button value="article">科普文章</el-radio-button>
          <el-radio-button value="hotline">援助热线</el-radio-button>
        </el-radio-group>
      </div>

      <div class="res-cards">
        <div
          v-for="item in resources"
          :key="item.id"
          class="res-card"
          :class="{ hotline: item.resource_type === 'hotline' }"
        >
          <div class="res-top">
            <el-tag size="small" :type="item.resource_type === 'hotline' ? 'danger' : 'info'">
              {{ item.resource_type_label }} · {{ item.category }}
            </el-tag>
            <el-tag v-if="item.is_recommended" size="small" type="success" effect="dark">推荐</el-tag>
          </div>
          <h3 class="res-title">{{ item.title }}</h3>
          <p class="muted-text res-summary">{{ item.summary }}</p>
          <div class="res-foot">
            <span class="muted-text">
              {{ item.duration_minutes > 0 ? `约 ${item.duration_minutes} 分钟` : '24小时免费热线' }} · {{ item.view_count }} 次使用
            </span>
            <div class="res-foot-actions">
              <el-button
                v-if="item.resource_type === 'audio'"
                size="small"
                :type="audioPlaying && playingResourceId === item.id ? 'warning' : 'success'"
                plain
                @click="toggleResourcePreview(item)"
              >
                {{ audioPlaying && playingResourceId === item.id ? '暂停' : '试听' }}
              </el-button>
              <el-button size="small" type="primary" plain @click="openResource(item)">查看详情</el-button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 底部：本人练习打卡历史 -->
    <div class="page-card">
      <div class="toolbar">
        <h2 class="section-title" style="margin: 0">放松训练记录</h2>
        <span class="muted-text">累计 <strong>{{ practiceTotal }}</strong> 次 / <strong>{{ practiceMinutes }}</strong> 分钟</span>
      </div>
      <el-table v-if="practices.length" :data="practices" stripe size="small" style="margin-top: 12px">
        <el-table-column prop="resource_title" label="课程 / 练习" min-width="200" />
        <el-table-column prop="completed_minutes" label="时长(分)" width="90" />
        <el-table-column prop="mood_after_score" label="舒缓评分" width="90" />
        <el-table-column prop="note" label="备注" min-width="200" />
        <el-table-column label="时间" width="160">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
      </el-table>
      <el-empty v-else description="暂无练习记录" />
    </div>

    <!-- 课程图文详情与打卡弹窗 -->
    <el-dialog v-model="detailVisible" :title="activeItem?.title || '课程详情'" width="580px">
      <template v-if="activeItem">
        <div v-if="activeItem.resource_type === 'audio'" class="modal-audio-bar">
          <div class="modal-audio-left">
            <el-button
              size="small"
              :type="audioPlaying ? 'warning' : 'primary'"
              @click="toggleAudioPlayback"
            >
              <el-icon style="margin-right: 4px">
                <VideoPause v-if="audioPlaying" />
                <VideoPlay v-else />
              </el-icon>
              {{ audioPlaying ? '暂停音乐' : '播放音乐' }}
            </el-button>
            <span class="muted-text" style="font-size: 12.5px">
              {{ currentTrack.label }}<template v-if="audioDuration > 0"> · {{ formattedCurrent }} / {{ formattedDuration }}</template>
            </span>
          </div>
          <div class="modal-track-pills">
            <button
              v-for="track in AUDIO_TRACKS"
              :key="track.key"
              type="button"
              class="track-pill modal-pill"
              :class="{ active: selectedTrackKey === track.key }"
              @click="chooseTrack(track.key)"
            >
              {{ track.label }}
            </button>
          </div>
        </div>
        <div class="res-content">{{ activeItem.content || activeItem.summary }}</div>
        <el-divider v-if="activeItem.resource_type !== 'hotline'" content-position="left">记录本次练习</el-divider>
        <el-form v-if="activeItem.resource_type !== 'hotline'" :model="practiceForm" label-position="top">
          <el-row :gutter="12">
            <el-col :span="12">
              <el-form-item label="完成时长（分钟）">
                <el-input-number v-model="practiceForm.completed_minutes" :min="1" :max="120" style="width: 100%" />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item :label="`练习后舒缓评分：${practiceForm.mood_after_score} 分`">
                <el-slider v-model="practiceForm.mood_after_score" :min="1" :max="10" />
              </el-form-item>
            </el-col>
          </el-row>
          <el-form-item label="备注（选填）">
            <el-input v-model="practiceForm.note" placeholder="例如：呼吸放缓，肩颈放松" maxlength="255" />
          </el-form-item>
        </el-form>
      </template>
      <template #footer>
        <el-button @click="detailVisible = false">关闭</el-button>
        <el-button
          v-if="activeItem && activeItem.resource_type !== 'hotline'"
          type="primary"
          @click="submitPractice"
        >
          保存记录
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/**
 * 考生端【放松训练与自助资源】：
 * 1. 内置可点击 4-7-8 呼吸引导球（开始/暂停/继续/重置一体化状态机 + rAF 鼠标 3D 微视差与光泽跟随）；
 * 2. 原生 HTML5 <audio> 接入本地舒缓纯音乐（默认音量 30%，支持无缝循环与音量淡入淡出过渡）。
 */
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { VideoPause, VideoPlay } from '@element-plus/icons-vue'
import request from '@/utils/request'

// 本地纯音乐曲目配置（存放于 frontend/public/audio/，兼容根目录与静态托管相对路径）
const AUDIO_TRACKS = [
  { key: 'calm-lofi', label: '轻律钢琴', src: `${import.meta.env.BASE_URL}audio/calm-lofi-piano.mp3` },
  { key: 'peaceful-sea', label: '海畔钢琴', src: `${import.meta.env.BASE_URL}audio/peaceful-sea-piano.mp3` },
]

// 默认音量固定为 30%（0.3），播放/暂停/切歌过渡时长（毫秒）
const DEFAULT_VOLUME_PCT = 30
const FADE_IN_MS = 420
const FADE_OUT_MS = 340

const loading = ref(false)
const filterType = ref('')
const resources = ref([])
const matchedTags = ref([])
const practices = ref([])
const practiceTotal = ref(0)
const practiceMinutes = ref(0)

const detailVisible = ref(false)
const activeItem = ref(null)
const practiceForm = reactive({ completed_minutes: 5, mood_after_score: 7, note: '' })

// ==================== 原生 HTML5 <audio> 播放器状态与淡入淡出控制 ====================
const audioRef = ref(null)
const selectedTrackKey = ref(AUDIO_TRACKS[0].key)
const audioPlaying = ref(false)
const audioMuted = ref(false)
const audioVolumePct = ref(DEFAULT_VOLUME_PCT)
const audioCurrentSec = ref(0)
const audioDuration = ref(0)
const playingResourceId = ref(null)
// 记录用户是否主动暂停音乐，避免呼吸训练重入时违背用户意愿强行恢复
const userManuallyPaused = ref(false)

let fadeRafId = null
let audioOpToken = 0

const currentTrack = computed(
  () => AUDIO_TRACKS.find((t) => t.key === selectedTrackKey.value) || AUDIO_TRACKS[0],
)

function formatSec(sec) {
  const safe = Math.max(0, Math.floor(Number(sec) || 0))
  const m = String(Math.floor(safe / 60)).padStart(2, '0')
  const s = String(safe % 60).padStart(2, '0')
  return `${m}:${s}`
}

const formattedCurrent = computed(() => formatSec(audioCurrentSec.value))
const formattedDuration = computed(() => formatSec(audioDuration.value))

const audioStatusText = computed(() => {
  if (audioPlaying.value) return '播放中'
  if (audioCurrentSec.value > 0) return '已暂停'
  return '未播放'
})

function getTargetVolume() {
  if (audioMuted.value) return 0
  return Math.max(0, Math.min(1, audioVolumePct.value / 100))
}

function cancelVolumeFade() {
  if (fadeRafId !== null) {
    window.cancelAnimationFrame(fadeRafId)
    fadeRafId = null
  }
}

/** 平滑渐变音量（淡入/淡出），避免播放/暂停/切歌时出现生硬切断 */
function fadeVolumeTo(target, durationMs, token) {
  return new Promise((resolve) => {
    const el = audioRef.value
    cancelVolumeFade()
    if (!el) {
      resolve(false)
      return
    }
    const safeTarget = Math.max(0, Math.min(1, target))
    const startVol = Math.max(0, Math.min(1, el.volume))
    if (durationMs <= 0 || Math.abs(safeTarget - startVol) < 0.005) {
      el.volume = safeTarget
      resolve(token === audioOpToken)
      return
    }
    const startTime = performance.now()
    const step = (now) => {
      if (token !== audioOpToken) {
        fadeRafId = null
        resolve(false)
        return
      }
      const progress = Math.min(1, (now - startTime) / durationMs)
      // 缓动曲线让音量起伏更自然
      const eased = 1 - (1 - progress) * (1 - progress)
      el.volume = startVol + (safeTarget - startVol) * eased
      if (progress < 1) {
        fadeRafId = window.requestAnimationFrame(step)
      } else {
        el.volume = safeTarget
        fadeRafId = null
        resolve(true)
      }
    }
    fadeRafId = window.requestAnimationFrame(step)
  })
}

async function playCurrentAudio({ fromStart = false, silentOnError = false } = {}) {
  const el = audioRef.value
  if (!el) return false
  const token = ++audioOpToken
  cancelVolumeFade()
  try {
    if (fromStart) {
      el.currentTime = 0
      audioCurrentSec.value = 0
    }
    el.muted = false
    el.volume = 0
    await el.play()
    if (token !== audioOpToken) return false
    audioPlaying.value = true
    userManuallyPaused.value = false
    await fadeVolumeTo(getTargetVolume(), FADE_IN_MS, token)
    return true
  } catch (err) {
    if (token === audioOpToken) {
      audioPlaying.value = false
      el.volume = getTargetVolume()
      if (!silentOnError) {
        ElMessage.warning('音频暂时无法播放，请检查浏览器音频权限')
      }
    }
    return false
  }
}

async function pauseCurrentAudio({ manual = true } = {}) {
  const el = audioRef.value
  if (!el) return
  const token = ++audioOpToken
  if (manual) {
    userManuallyPaused.value = true
  }
  playingResourceId.value = null
  if (!el.paused) {
    const completed = await fadeVolumeTo(0, FADE_OUT_MS, token)
    if (!completed || token !== audioOpToken) return
    el.pause()
  }
  audioPlaying.value = false
  el.volume = getTargetVolume()
}

async function toggleAudioPlayback() {
  if (audioPlaying.value) {
    await pauseCurrentAudio({ manual: true })
    return
  }
  await playCurrentAudio()
}

/** 切换纯音乐曲目：若正在播放则先淡出旧曲，再加载并淡入新曲 */
async function chooseTrack(key) {
  if (key === selectedTrackKey.value) return
  const nextTrack = AUDIO_TRACKS.find((t) => t.key === key)
  const el = audioRef.value
  if (!nextTrack || !el) return

  const wasPlaying = audioPlaying.value
  const token = ++audioOpToken
  playingResourceId.value = null

  if (wasPlaying && !el.paused) {
    const completed = await fadeVolumeTo(0, FADE_OUT_MS, token)
    if (!completed || token !== audioOpToken) return
    el.pause()
  }

  selectedTrackKey.value = key
  audioCurrentSec.value = 0
  audioDuration.value = 0
  await nextTick()
  if (token !== audioOpToken) return
  el.load()

  if (wasPlaying) {
    try {
      el.muted = false
      el.volume = 0
      await el.play()
      if (token !== audioOpToken) return
      audioPlaying.value = true
      userManuallyPaused.value = false
      await fadeVolumeTo(getTargetVolume(), FADE_IN_MS, token)
    } catch {
      if (token === audioOpToken) {
        audioPlaying.value = false
        el.volume = getTargetVolume()
      }
    }
  } else {
    el.volume = getTargetVolume()
  }
}

function onVolumeChange(val) {
  const v = Math.max(0, Math.min(100, Number(val) || 0))
  audioVolumePct.value = v
  if (v > 0 && audioMuted.value) {
    audioMuted.value = false
  }
  cancelVolumeFade()
  if (audioRef.value) {
    audioRef.value.muted = false
    audioRef.value.volume = getTargetVolume()
  }
}

async function toggleMute() {
  audioMuted.value = !audioMuted.value
  const token = ++audioOpToken
  if (audioRef.value && !audioRef.value.paused) {
    await fadeVolumeTo(getTargetVolume(), 220, token)
  } else if (audioRef.value) {
    audioRef.value.volume = getTargetVolume()
  }
}

function onAudioMetadata() {
  const el = audioRef.value
  if (!el) return
  if (Number.isFinite(el.duration) && el.duration > 0) {
    audioDuration.value = el.duration
  }
  if (!audioPlaying.value) {
    el.volume = getTargetVolume()
  }
}

function onAudioTimeUpdate() {
  const el = audioRef.value
  if (el) {
    audioCurrentSec.value = el.currentTime || 0
  }
}

function onAudioError() {
  audioPlaying.value = false
  playingResourceId.value = null
  ElMessage.warning('本地音频文件加载失败，请确认音频资源存在')
}

/** 卡片上的“试听”快捷按钮：映射到两首本地纯音乐并支持平滑切换 */
async function toggleResourcePreview(item) {
  if (audioPlaying.value && playingResourceId.value === item.id) {
    await pauseCurrentAudio({ manual: true })
    return
  }
  const targetKey = item.title?.includes('肌肉') || item.category?.includes('肌肉')
    ? 'peaceful-sea'
    : 'calm-lofi'
  playingResourceId.value = item.id
  if (selectedTrackKey.value !== targetKey) {
    const prevPlaying = audioPlaying.value
    await chooseTrack(targetKey)
    playingResourceId.value = item.id
    if (!prevPlaying) {
      await playCurrentAudio({ fromStart: true })
    }
    return
  }
  await playCurrentAudio()
}

// ==================== 4-7-8 呼吸训练状态机 ====================
const TOTAL_CYCLES = 4
const PHASES = [
  { key: 'inhale', label: '吸气', seconds: 4, transition: '3.9s cubic-bezier(0.37, 0, 0.63, 1)' },
  { key: 'hold', label: '屏息', seconds: 7, transition: '0.6s ease-out' },
  { key: 'exhale', label: '呼气', seconds: 8, transition: '7.9s cubic-bezier(0.37, 0, 0.63, 1)' },
]

// 状态：idle（未开始）| running（运行中）| paused（已暂停）| done（已完成）
const breathState = ref('idle')
const breathPhaseIdx = ref(0)
const breathSec = ref(PHASES[0].seconds)
const breathCycle = ref(0)
let timerId = null

const currentPhase = computed(() => PHASES[breathPhaseIdx.value] || PHASES[0])

const breathVisualClass = computed(() => {
  if (breathState.value === 'idle' || breathState.value === 'done') return 'idle'
  return currentPhase.value.key
})

const orbTransitionDuration = computed(() => {
  if (breathState.value !== 'running') return '0.55s'
  return currentPhase.value.key === 'inhale'
    ? '3.9s'
    : currentPhase.value.key === 'exhale'
      ? '7.9s'
      : '0.6s'
})

const primaryBtnText = computed(() => {
  if (breathState.value === 'running') return '暂停练习'
  if (breathState.value === 'paused') return '继续练习'
  if (breathState.value === 'done') return '重新开始'
  return '开始练习'
})

const orbMainText = computed(() => {
  if (breathState.value === 'running') return `${currentPhase.value.label} · ${breathSec.value}s`
  if (breathState.value === 'paused') return '已暂停'
  if (breathState.value === 'done') return '已完成'
  return '点击开始'
})

const orbSubText = computed(() => {
  if (breathState.value === 'running') return `第 ${breathCycle.value + 1} / ${TOTAL_CYCLES} 轮`
  if (breathState.value === 'paused') return `${currentPhase.value.label} ${breathSec.value}s · 点击继续`
  if (breathState.value === 'done') return '点击再练一轮'
  return '4-7-8 呼吸'
})

const orbAriaLabel = computed(() => `${orbMainText.value}，${orbSubText.value}`)

function clearBreathTimer() {
  if (timerId !== null) {
    window.clearInterval(timerId)
    timerId = null
  }
}

function startCountdownLoop() {
  clearBreathTimer()
  timerId = window.setInterval(() => {
    breathSec.value -= 1
    if (breathSec.value <= 0) {
      breathPhaseIdx.value += 1
      if (breathPhaseIdx.value >= PHASES.length) {
        breathPhaseIdx.value = 0
        breathCycle.value += 1
        if (breathCycle.value >= TOTAL_CYCLES) {
          clearBreathTimer()
          breathState.value = 'done'
          breathSec.value = PHASES[0].seconds
          ElMessage.success('已完成 4 轮 4-7-8 呼吸练习')
          return
        }
      }
      breathSec.value = PHASES[breathPhaseIdx.value].seconds
    }
  }, 1000)
}

/** 圆球与按钮共享的统一切换入口：开始 / 暂停 / 继续 / 重新开始（若音乐未暂停且未静音，则同步淡入播放） */
function toggleBreathing() {
  if (breathState.value === 'running') {
    clearBreathTimer()
    breathState.value = 'paused'
    return
  }
  if (!audioPlaying.value && !audioMuted.value && !userManuallyPaused.value) {
    playCurrentAudio({ silentOnError: true })
  }
  if (breathState.value === 'paused') {
    breathState.value = 'running'
    startCountdownLoop()
    return
  }
  // idle 或 done：从头开始
  breathCycle.value = 0
  breathPhaseIdx.value = 0
  breathSec.value = PHASES[0].seconds
  breathState.value = 'running'
  startCountdownLoop()
}

function resetBreathing() {
  clearBreathTimer()
  breathState.value = 'idle'
  breathCycle.value = 0
  breathPhaseIdx.value = 0
  breathSec.value = PHASES[0].seconds
}

// ==================== rAF 鼠标微视差与光泽跟随 ====================
const stageRef = ref(null)
const tiltRef = ref(null)

const pointerTarget = { tx: 0, ty: 0, rx: 0, ry: 0, gx: 38, gy: 32 }
const pointerCurrent = { tx: 0, ty: 0, rx: 0, ry: 0, gx: 38, gy: 32 }
let rafId = null

function applyPointerVars() {
  const el = tiltRef.value
  if (!el) return
  el.style.setProperty('--tx', `${pointerCurrent.tx.toFixed(2)}px`)
  el.style.setProperty('--ty', `${pointerCurrent.ty.toFixed(2)}px`)
  el.style.setProperty('--rx', `${pointerCurrent.rx.toFixed(2)}deg`)
  el.style.setProperty('--ry', `${pointerCurrent.ry.toFixed(2)}deg`)
  el.style.setProperty('--gx', `${pointerCurrent.gx.toFixed(1)}%`)
  el.style.setProperty('--gy', `${pointerCurrent.gy.toFixed(1)}%`)
}

function stepPointerAnimation() {
  const lerp = 0.14
  let maxDelta = 0
  for (const key of Object.keys(pointerTarget)) {
    const delta = pointerTarget[key] - pointerCurrent[key]
    pointerCurrent[key] += delta * lerp
    if (Math.abs(delta) > maxDelta) maxDelta = Math.abs(delta)
  }
  applyPointerVars()
  if (maxDelta > 0.04) {
    rafId = window.requestAnimationFrame(stepPointerAnimation)
  } else {
    rafId = null
  }
}

function schedulePointerFrame() {
  if (rafId === null) {
    rafId = window.requestAnimationFrame(stepPointerAnimation)
  }
}

function onStageMouseMove(evt) {
  const stage = stageRef.value
  if (!stage) return
  const rect = stage.getBoundingClientRect()
  const nx = Math.max(-1, Math.min(1, ((evt.clientX - rect.left) / rect.width) * 2 - 1))
  const ny = Math.max(-1, Math.min(1, ((evt.clientY - rect.top) / rect.height) * 2 - 1))
  pointerTarget.tx = nx * 9
  pointerTarget.ty = ny * 9
  pointerTarget.ry = nx * 11
  pointerTarget.rx = -ny * 11
  pointerTarget.gx = 50 + nx * 28
  pointerTarget.gy = 50 + ny * 28
  schedulePointerFrame()
}

function onStageMouseLeave() {
  pointerTarget.tx = 0
  pointerTarget.ty = 0
  pointerTarget.rx = 0
  pointerTarget.ry = 0
  pointerTarget.gx = 38
  pointerTarget.gy = 32
  schedulePointerFrame()
}

// ==================== 资源与打卡数据请求 ====================
async function fetchResources() {
  loading.value = true
  try {
    const params = filterType.value ? { resource_type: filterType.value } : {}
    const data = await request.get('/student/resources', { params })
    resources.value = data.items || []
    matchedTags.value = data.matched_tags || []
  } finally {
    loading.value = false
  }
}

async function fetchPractices() {
  const data = await request.get('/student/practices')
  practices.value = data.items || []
  practiceTotal.value = data.total_count || 0
  practiceMinutes.value = data.total_minutes || 0
}

function openResource(item) {
  activeItem.value = item
  practiceForm.completed_minutes = item.duration_minutes > 0 ? item.duration_minutes : 5
  practiceForm.mood_after_score = 7
  practiceForm.note = ''
  detailVisible.value = true
}

async function submitPractice() {
  await request.post(`/student/resources/${activeItem.value.id}/practice`, practiceForm)
  ElMessage.success('已记录练习打卡')
  detailVisible.value = false
  await Promise.all([fetchResources(), fetchPractices()])
}

function formatTime(val) {
  return val ? String(val).replace('T', ' ').slice(0, 16) : ''
}

onMounted(() => {
  applyPointerVars()
  if (audioRef.value) {
    audioRef.value.volume = getTargetVolume()
  }
  fetchResources()
  fetchPractices()
})

onBeforeUnmount(() => {
  clearBreathTimer()
  audioOpToken += 1
  cancelVolumeFade()
  if (audioRef.value) {
    audioRef.value.pause()
  }
  if (rafId !== null) {
    window.cancelAnimationFrame(rafId)
    rafId = null
  }
})
</script>

<style scoped>
.resources-grid {
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.breath-card {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 32px;
  flex-wrap: wrap;
  background:
    radial-gradient(56% 110% at 86% 50%, rgba(232, 201, 138, 0.22) 0%, transparent 72%),
    linear-gradient(135deg, #fffdf9 0%, #f5f0e6 100%);
}

.breath-left {
  flex: 1;
  min-width: 260px;
}

.tag-chip {
  display: inline-block;
  font-size: 12px;
  font-weight: 500;
  color: var(--warm-sage-deep);
  background: rgba(107, 144, 128, 0.13);
  padding: 5px 14px;
  border-radius: 999px;
}

.breath-controls {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
}

.cycle-text {
  margin-left: 2px;
}

/* 交互舞台：扩大鼠标捕获区域，留出放大动画与光晕空间 */
.breath-stage {
  position: relative;
  width: 220px;
  height: 220px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  user-select: none;
}

/* 外层柔光扩散圈 */
.breath-halo {
  position: absolute;
  width: 146px;
  height: 146px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(107, 144, 128, 0.20) 0%, rgba(232, 201, 138, 0.08) 55%, transparent 75%);
  pointer-events: none;
  transition: transform 0.8s ease, opacity 0.6s ease;
}

.breath-halo.inhale {
  transform: scale(1.48);
  transition-duration: 3.9s;
  opacity: 0.95;
}

.breath-halo.hold {
  transform: scale(1.48);
  opacity: 0.88;
  animation: haloPulse 2.4s ease-in-out infinite;
}

.breath-halo.exhale {
  transform: scale(1);
  transition-duration: 7.9s;
  opacity: 0.55;
}

.breath-halo.paused {
  animation-play-state: paused;
  opacity: 0.6;
}

@keyframes haloPulse {
  0%, 100% { transform: scale(1.44); opacity: 0.72; }
  50% { transform: scale(1.56); opacity: 0.98; }
}

/* 第 1 层：3D 鼠标微视差 / 倾斜（rAF 实时写 CSS 变量） */
.breath-orb-tilt {
  --tx: 0px;
  --ty: 0px;
  --rx: 0deg;
  --ry: 0deg;
  --gx: 38%;
  --gy: 32%;
  transform: perspective(560px) translate3d(var(--tx), var(--ty), 0) rotateX(var(--rx)) rotateY(var(--ry));
  will-change: transform;
}

/* 第 2 层：呼吸节奏缩放 */
.breath-orb-scale {
  transition-property: transform;
  transition-timing-function: cubic-bezier(0.37, 0, 0.63, 1);
  will-change: transform;
}

.breath-orb-scale.idle {
  transform: scale(1);
}

.breath-stage:hover .breath-orb-scale.idle {
  transform: scale(1.06);
  transition-duration: 0.35s !important;
}

.breath-orb-scale.inhale {
  transform: scale(1.30);
}

.breath-orb-scale.hold {
  transform: scale(1.30);
  animation: holdBreathPulse 2.4s ease-in-out infinite;
}

.breath-orb-scale.exhale {
  transform: scale(0.92);
}

.breath-orb-scale.paused {
  animation-play-state: paused;
}

@keyframes holdBreathPulse {
  0%, 100% { transform: scale(1.28); }
  50% { transform: scale(1.33); }
}

/* 第 3 层：真正可点击的圆球按钮（hover 浮起光泽 + active 回弹） */
.breath-orb-press {
  position: relative;
  width: 142px;
  height: 142px;
  border-radius: 50%;
  border: none;
  padding: 12px;
  cursor: pointer;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
  background: radial-gradient(
    circle at 36% 32%,
    #fffdf7 0%,
    rgba(232, 201, 138, 0.44) 46%,
    rgba(107, 144, 128, 0.34) 100%
  );
  box-shadow:
    0 12px 32px rgba(107, 144, 128, 0.22),
    inset 0 2px 18px rgba(255, 253, 249, 0.78);
  color: #456558;
  font-family: inherit;
  transition: transform 0.18s cubic-bezier(0.25, 0.8, 0.25, 1),
    box-shadow 0.35s ease,
    background 0.8s ease,
    opacity 0.25s ease;
  outline: none;
}

.breath-orb-press:hover {
  box-shadow:
    0 18px 42px rgba(107, 144, 128, 0.30),
    0 0 28px rgba(232, 201, 138, 0.32),
    inset 0 2px 22px rgba(255, 253, 249, 0.9);
}

.breath-orb-press:focus-visible {
  box-shadow:
    0 0 0 4px rgba(107, 144, 128, 0.28),
    0 16px 38px rgba(107, 144, 128, 0.26);
}

.breath-orb-press:active {
  transform: scale(0.93);
}

.breath-orb-press.inhale {
  background: radial-gradient(
    circle at 36% 32%,
    #fffdf8 0%,
    rgba(138, 178, 160, 0.42) 52%,
    rgba(107, 144, 128, 0.36) 100%
  );
}

.breath-orb-press.hold {
  background: radial-gradient(
    circle at 36% 32%,
    #fffdf8 0%,
    rgba(232, 201, 138, 0.56) 54%,
    rgba(221, 161, 126, 0.32) 100%
  );
}

.breath-orb-press.exhale {
  background: radial-gradient(
    circle at 38% 36%,
    #fffdf9 0%,
    rgba(237, 232, 222, 0.82) 60%,
    rgba(181, 198, 189, 0.42) 100%
  );
}

.breath-orb-press.paused {
  opacity: 0.88;
}

/* 跟随鼠标的高光层 */
.orb-glare {
  position: absolute;
  inset: 0;
  border-radius: 50%;
  background: radial-gradient(
    circle at var(--gx) var(--gy),
    rgba(255, 253, 249, 0.72) 0%,
    rgba(255, 253, 249, 0.14) 36%,
    transparent 65%
  );
  pointer-events: none;
  opacity: 0.8;
  transition: opacity 0.25s ease;
}

.breath-stage:hover .orb-glare {
  opacity: 1;
}

.orb-content {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 5px;
  text-align: center;
}

.breath-phase-label {
  font-size: 16.5px;
  font-weight: 600;
  line-height: 1.3;
  color: #3f5c50;
  font-variant-numeric: tabular-nums;
}

.breath-sub-label {
  font-size: 11.5px;
  line-height: 1.3;
  color: #6b766f;
  font-variant-numeric: tabular-nums;
}

/* 背景纯音乐播放器卡片（温暖无边框纸感样式） */
.audio-card {
  padding: 20px 26px;
}

.audio-main-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 20px;
  flex-wrap: wrap;
}

.audio-left {
  display: flex;
  align-items: center;
  gap: 14px;
  flex: 1;
  min-width: 260px;
}

.audio-meta {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.audio-title-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.audio-heading {
  margin: 0;
  font-size: 15.5px;
}

.audio-status {
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  background: #f2ece2;
  color: var(--text-secondary);
}

.audio-status.active {
  background: rgba(93, 138, 123, 0.14);
  color: #497264;
  font-weight: 500;
}

.audio-time {
  font-size: 12px;
  color: var(--text-secondary);
  font-variant-numeric: tabular-nums;
}

.wave-bars {
  width: 38px;
  height: 38px;
  border-radius: 14px;
  background: #f4eee4;
  display: inline-flex;
  align-items: flex-end;
  justify-content: center;
  gap: 3px;
  padding-bottom: 10px;
  flex-shrink: 0;
}

.wave-bars span {
  width: 3px;
  height: 6px;
  border-radius: 99px;
  background: #a99f94;
  transition: background-color 0.25s ease;
}

.wave-bars.playing span {
  background: #5d8a7b;
  animation: soundWave 1.1s ease-in-out infinite;
}

.wave-bars.playing span:nth-child(2) {
  animation-delay: 0.22s;
}

.wave-bars.playing span:nth-child(3) {
  animation-delay: 0.44s;
}

@keyframes soundWave {
  0%, 100% { height: 6px; }
  50% { height: 17px; }
}

.track-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.track-pill {
  border: none;
  background: #f4efe6;
  color: var(--text-body);
  padding: 7px 18px;
  border-radius: 999px;
  font-size: 13.5px;
  font-weight: 500;
  cursor: pointer;
  font-family: inherit;
  transition: background-color 0.2s ease, color 0.2s ease, transform 0.16s ease, box-shadow 0.2s ease;
}

.track-pill:hover {
  background: #ebe3d6;
}

.track-pill:active {
  transform: scale(0.97);
}

.track-pill.active {
  background: #5d8a7b;
  color: #fffdf9;
  font-weight: 500;
  box-shadow: 0 6px 14px rgba(93, 138, 123, 0.22);
}

.track-pill.modal-pill {
  padding: 5px 13px;
  font-size: 12.5px;
}

.audio-right {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.play-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 38px;
  padding: 0 20px;
  border: none;
  border-radius: 999px;
  background: #5d8a7b;
  color: #fffdf9;
  font-size: 13.5px;
  font-weight: 500;
  font-family: inherit;
  cursor: pointer;
  box-shadow: 0 6px 16px rgba(93, 138, 123, 0.22);
  transition: background-color 0.2s ease, transform 0.16s ease, box-shadow 0.2s ease;
}

.play-btn:hover {
  background: #50786a;
}

.play-btn:active {
  transform: scale(0.96);
}

.play-btn.playing {
  background: rgba(93, 138, 123, 0.15);
  color: #45695c;
  box-shadow: none;
}

.play-btn.playing:hover {
  background: rgba(93, 138, 123, 0.22);
}

.vol-wrap {
  --el-slider-main-bg-color: #5d8a7b;
  --el-slider-runway-bg-color: #e4ddd2;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 38px;
  padding: 0 14px 0 8px;
  border-radius: 999px;
  background: #f6f1e8;
}

.mute-btn {
  width: 28px;
  height: 28px;
  border: none;
  border-radius: 50%;
  background: transparent;
  color: #5d8a7b;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  padding: 0;
  transition: background-color 0.2s ease, color 0.2s ease;
}

.mute-btn:hover {
  background: rgba(93, 138, 123, 0.12);
}

.mute-btn.muted {
  color: #9e958b;
}

.vol-slider {
  width: 108px;
}

.vol-num {
  width: 34px;
  text-align: right;
  font-size: 12px;
  color: var(--text-secondary);
  font-variant-numeric: tabular-nums;
}

.res-foot-actions {
  display: flex;
  align-items: center;
  gap: 6px;
}

.modal-audio-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  padding: 12px 16px;
  border-radius: 16px;
  background: #f7f3ec;
  margin-bottom: 14px;
}

.modal-audio-left {
  display: flex;
  align-items: center;
  gap: 10px;
}

.modal-track-pills {
  display: flex;
  align-items: center;
  gap: 6px;
}

/* 课程与资源卡片 */
.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.res-cards {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  margin-top: 16px;
}

.res-card {
  padding: 20px 22px;
  border-radius: 22px;
  border: none;
  background: #f8f4ec;
  display: flex;
  flex-direction: column;
  gap: 11px;
  transition: transform 0.22s ease, background-color 0.22s ease, box-shadow 0.22s ease;
}

.res-card:hover {
  background: #f2ece0;
  transform: translateY(-2px);
  box-shadow: 0 10px 24px rgba(74, 65, 55, 0.06);
}

.res-card.hotline {
  background: #faf0ed;
}

.res-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.res-title {
  margin: 0;
  font-size: 15px;
  color: var(--text-main);
}

.res-summary {
  margin: 0;
  min-height: 40px;
}

.res-foot {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: auto;
}

.res-content {
  padding: 18px 20px;
  border-radius: 18px;
  background: #f8f4ec;
  line-height: 1.9;
  color: var(--text-body);
  white-space: pre-wrap;
}

@media (max-width: 1024px) {
  .res-cards {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 680px) {
  .res-cards {
    grid-template-columns: 1fr;
  }

  .breath-card {
    justify-content: center;
    text-align: center;
  }

  .breath-controls {
    justify-content: center;
  }

  .audio-card {
    padding: 18px 16px;
  }

  .audio-left {
    min-width: 0;
    width: 100%;
  }

  .audio-right {
    width: 100%;
    justify-content: space-between;
    gap: 10px;
  }

  .vol-wrap {
    flex: 1;
    min-width: 0;
  }

  .vol-slider {
    flex: 1;
    width: auto;
    min-width: 64px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .breath-orb-tilt,
  .breath-orb-scale,
  .breath-halo {
    animation: none !important;
    transition-duration: 0.15s !important;
  }
}
</style>
