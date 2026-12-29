/**
 * 纯前端离线 / 静态部署模式（VITE_STANDALONE_MODE=true）本地数据与 Axios 适配器。
 * 说明：
 * 1. 开启独立模式后，所有业务请求均在本模块内通过 localStorage 读写并动态计算，不请求 FastAPI/MySQL；
 * 2. 首次访问自动初始化贴合当下日期的示例打卡、日常小记、量表测评历史与作息数据，打开即可体验完整界面；
 * 3. 不影响原有全栈联调模式（默认构建下本模块不会被激活）。
 */

const DB_STORAGE_KEY = 'esg_standalone_db_v1'
const TOKEN_PREFIX = 'standalone-local-token-'

const pad2 = (n) => String(n).padStart(2, '0')
const formatLocalDate = (d) =>
  `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`
const formatIsoNow = (d = new Date()) =>
  `${formatLocalDate(d)}T${pad2(d.getHours())}:${pad2(d.getMinutes())}:${pad2(d.getSeconds())}`

function offsetDate(daysOffset) {
  const d = new Date()
  d.setHours(0, 0, 0, 0)
  d.setDate(d.getDate() + daysOffset)
  return formatLocalDate(d)
}

function offsetIso(daysOffset, hour = 21, minute = 30) {
  return `${offsetDate(daysOffset)}T${pad2(hour)}:${pad2(minute)}:00`
}

const EXAM_TYPE_LABELS = {
  postgraduate: '考研',
  civil_service: '考公',
  both: '考公考研双备考',
}

const PREP_STAGE_LABELS = {
  early: '早期准备',
  mid: '中期复习',
  sprint: '考前冲刺',
}

const WARNING_LABELS = {
  0: '平稳',
  1: '轻度关注',
  2: '中度预警',
  3: '高风险提醒',
}

const CONSULT_MODE_LABELS = {
  online: '线上视频',
  offline: '校内面询',
  phone: '电话咨询',
}

const APPT_STATUS_LABELS = {
  0: '待确认',
  1: '已确认',
  2: '已完成',
  3: '已取消',
}

const RESOURCE_TYPE_LABELS = {
  audio: '放松音频',
  exercise: '交互练习',
  article: '科普文章',
  hotline: '援助热线',
}

function maskName(name) {
  if (!name) return '备考同学'
  const str = String(name).trim()
  if (str.length <= 1) return `${str}*`
  return `${str[0]}${'*'.repeat(Math.min(2, str.length - 1))}`
}

function maskPhone(phone) {
  if (!phone) return ''
  const s = String(phone).trim()
  if (s.length >= 7) return `${s.slice(0, 3)}****${s.slice(-4)}`
  return `${s.slice(0, 1)}****`
}

function formatUserProfile(account) {
  return {
    id: account.id,
    username: account.username,
    role_code: 'student',
    role_label: '考生',
    nickname: account.nickname || account.real_name || '备考体验同学',
    real_name_masked: maskName(account.real_name || account.username),
    phone_masked: maskPhone(account.phone),
    exam_type: account.exam_type || 'postgraduate',
    exam_type_label: EXAM_TYPE_LABELS[account.exam_type] || '考研',
    prep_stage: account.prep_stage || 'mid',
    prep_stage_label: PREP_STAGE_LABELS[account.prep_stage] || '中期复习',
    target_exam_date: account.target_exam_date || offsetDate(90),
    privacy_level: account.privacy_level ?? 1,
    emergency_contact_name_masked: account.emergency_contact_name
      ? maskName(account.emergency_contact_name)
      : '',
    emergency_contact_phone_masked: account.emergency_contact_phone
      ? maskPhone(account.emergency_contact_phone)
      : '',
  }
}

/** 标准化心理量表定义（离线可用，真实计分） */
const FIVE_POINT_PSS_OPTS = [
  { label: '从不', score: 0 },
  { label: '几乎不', score: 1 },
  { label: '有时', score: 2 },
  { label: '经常', score: 3 },
  { label: '总是', score: 4 },
]

const FOUR_POINT_FREQ_OPTS = [
  { label: '完全没有', score: 0 },
  { label: '有几天', score: 1 },
  { label: '超过一半时间', score: 2 },
  { label: '几乎每天', score: 3 },
]

const SCALES_CATALOG = [
  {
    id: 1,
    scale_code: 'PSS-10',
    scale_name: '感知压力量表（PSS-10）',
    category_label: '压力评估',
    version: '1.0',
    estimate_minutes: 3,
    min_score: 0,
    max_score: 40,
    reverse_nos: [4, 5, 7, 8],
    description: '评估近一个月内在备考与日常生活中对不可控、超负荷压力的主观感受。',
    questions: [
      '最近一个月，有多少次因为发生意料之外的事情而感到心烦意乱？',
      '最近一个月，有多少次感觉无法掌控自己生活中重要的事情？',
      '最近一个月，有多少次感到紧张和压力很大？',
      '最近一个月，有多少次对处理备考或个人问题的能力充满信心？',
      '最近一个月，有多少次觉得事情正按你的预期顺利发展？',
      '最近一个月，有多少次发现自己无法应对所有必须完成的学习任务？',
      '最近一个月，有多少次能够顺利控制生活中的烦躁情绪？',
      '最近一个月，有多少次觉得自己把复习节奏和状态掌控得很好？',
      '最近一个月，有多少次因为超出掌控范围的事情而生气或沮丧？',
      '最近一个月，有多少次觉得困难越积越多，多到自己很难克服？',
    ].map((content, idx) => ({
      question_no: idx + 1,
      content,
      options: FIVE_POINT_PSS_OPTS,
    })),
    norms: [
      {
        min: 0,
        max: 13,
        warning_level: 0,
        level_name: '平稳',
        summary: '当前主观感知压力处于较低水平，整体备考节奏相对可控，能够较好地应对日常任务。',
        advice: '继续保持规律作息与适度运动，每周预留半天休息时间以维持稳定的学习续航力。',
      },
      {
        min: 14,
        max: 21,
        warning_level: 1,
        level_name: '轻度关注',
        summary: '近期存在一定备考压力积累，偶有时间紧迫或计划未完成带来的焦虑感。',
        advice: '建议将周计划拆解为可完成的小目标，减少盲目攀比，晚间睡前可配合 4-7-8 呼吸练习放松。',
      },
      {
        min: 22,
        max: 29,
        warning_level: 2,
        level_name: '中度预警',
        summary: '最近一段时间压力负荷偏高，可能已出现精力下滑、睡眠受影响或反复自我怀疑。',
        advice: '建议适当下调近期学习时长目标、优先保证睡眠，并联系朋友、家人或预约心理咨询交流感受。',
      },
      {
        min: 30,
        max: 40,
        warning_level: 3,
        level_name: '高风险提醒',
        summary: '当前感知压力明显偏满，建议暂停高强度冲刺，先照顾身心恢复。',
        advice: '请及时向信任的家人、老师或专业心理咨询师寻求支持；必要时拨打 12356 全国心理援助热线。',
      },
    ],
  },
  {
    id: 2,
    scale_code: 'GAD-7',
    scale_name: '焦虑自评量表（GAD-7）',
    category_label: '情绪评估',
    version: '1.0',
    estimate_minutes: 2,
    min_score: 0,
    max_score: 21,
    reverse_nos: [],
    description: '快速了解近两周内紧张、担忧、难以放松等焦虑体验的频率与程度。',
    questions: [
      '感到紧张、焦虑或心烦意乱',
      '不能停止或控制担忧',
      '对各种各样的事情担忧过多',
      '很难放松下来',
      '由于坐立不安而很难静静待着',
      '变得容易烦恼或急躁',
      '感到似乎将有可怕的事情发生而害怕',
    ].map((content, idx) => ({
      question_no: idx + 1,
      content,
      options: FOUR_POINT_FREQ_OPTS,
    })),
    norms: [
      {
        min: 0,
        max: 4,
        warning_level: 0,
        level_name: '平稳',
        summary: '近期焦虑体验较少，情绪整体处于平稳区间。',
        advice: '保持当前的复习与休息平衡，持续记录每日状态即可。',
      },
      {
        min: 5,
        max: 9,
        warning_level: 1,
        level_name: '轻度关注',
        summary: '近两周偶有担心进度或模考波动引发的轻度紧绷感。',
        advice: '可把担心写进日常小记中区分“可控事项”与“不可控结果”，每天安排 10 分钟呼吸放松。',
      },
      {
        min: 10,
        max: 14,
        warning_level: 2,
        level_name: '中度预警',
        summary: '焦虑情绪出现频率偏高，可能影响到注意力集中与入睡效率。',
        advice: '建议缩短久坐复习块为 45 分钟/段，增加户外步行，并考虑预约心理支持对话。',
      },
      {
        min: 15,
        max: 21,
        warning_level: 3,
        level_name: '高风险提醒',
        summary: '近期焦虑困扰较为明显，建议主动寻求专业评估与支持。',
        advice: '请及时联系专业心理咨询机构或拨打 12356 / 400-161-9995 免费热线获得即时支持。',
      },
    ],
  },
  {
    id: 3,
    scale_code: 'PHQ-9',
    scale_name: '情绪状态自评量表（PHQ-9）',
    category_label: '情绪评估',
    version: '1.0',
    estimate_minutes: 2,
    min_score: 0,
    max_score: 27,
    reverse_nos: [],
    description: '了解近两周内在睡眠、精力、兴趣及自我评价等方面的状态变化。',
    questions: [
      '做事时提不起劲或没有兴趣',
      '感到心情低落、沮丧或无助',
      '入睡困难、睡不安稳或睡得过多',
      '感觉疲倦或没有活力',
      '食欲不振或吃得太多',
      '觉得自己很糟糕，或觉得自己让家人失望',
      '对事物专注有困难，例如看书或看网课',
      '动作或说话速度慢到别人已察觉，或相反坐立不安',
      '脑海中出现想要逃避或觉得撑下去太累的念头',
    ].map((content, idx) => ({
      question_no: idx + 1,
      content,
      options: FOUR_POINT_FREQ_OPTS,
    })),
    norms: [
      {
        min: 0,
        max: 4,
        warning_level: 0,
        level_name: '平稳',
        summary: '近期情绪活力良好，学习动力与日常兴趣基本保持正常。',
        advice: '继续维持规律作息，适当与身边同学交流备考心得。',
      },
      {
        min: 5,
        max: 9,
        warning_level: 1,
        level_name: '轻度关注',
        summary: '偶有疲惫或兴趣下降，可能与连续备考疲劳有关。',
        advice: '可以给自己安排一次半日休息，调整咖啡因摄入时间并保证 7 小时以上睡眠。',
      },
      {
        min: 10,
        max: 14,
        warning_level: 2,
        level_name: '中度预警',
        summary: '近期情绪耗竭感较明显，建议适当放缓复习节奏并多与外部建立连接。',
        advice: '请尝试向朋友、家人坦诚表达近况，或预约一次校内/线上心理咨询梳理压力源。',
      },
      {
        min: 15,
        max: 27,
        warning_level: 3,
        level_name: '高风险提醒',
        summary: '当前情绪低落程度较高，请务必优先关注自身安全与专业帮助。',
        advice: '建议立即联系信任的人陪伴或前往专业机构评估，全国心理援助热线：12356。',
      },
    ],
  },
]

function buildActionChecklist(warningLevel) {
  if (warningLevel >= 3) {
    return [
      '今天先暂停新增任务，保证今晚完整休息与睡眠',
      '联系一位信任的朋友、家人或辅导员聊 10 分钟',
      '如有持续困扰，拨打全国心理援助热线 12356 获取专业支持',
      '在“放松训练”中配合背景纯音乐完成 4 轮 4-7-8 呼吸练习',
    ]
  }
  if (warningLevel === 2) {
    return [
      '将明天的待办缩减到最核心的 3 项，其余顺延',
      '午后离开书桌快走或拉伸 20 分钟',
      '睡前 30 分钟放下手机，听一段舒缓钢琴曲帮助入睡',
      '若连续一周感觉紧绷，考虑预约一次心理咨询交流',
    ]
  }
  if (warningLevel === 1) {
    return [
      '晚上复盘时先记下今天已完成的 2 件小事',
      '按 45 分钟学习 + 10 分钟起身休息的节奏执行',
      '在“回顾小记”里记录一个具体的压力触发点并写下最小应对步骤',
    ]
  }
  return [
    '继续保持当前的规律作息与学习节奏',
    '每周留出半天时间做自己喜欢的非备考活动',
    '定期打卡观察睡眠与精力变化，及时察觉疲劳信号',
  ]
}

function createInitialDb() {
  const defaultAccount = {
    id: 1,
    username: 'student',
    password_plain: '123456',
    nickname: '备考体验同学',
    real_name: '张明远',
    phone: '13800138001',
    exam_type: 'postgraduate',
    prep_stage: 'mid',
    target_exam_date: offsetDate(90),
    privacy_level: 1,
    emergency_contact_name: '张建国',
    emergency_contact_phone: '13900139002',
  }

  // 生成最近 13 天（不含今天）的示例打卡记录，覆盖平稳/轻度/中度/高风险四色及日常小记
  const seedCheckinSpecs = [
    { offset: -13, stress: 4, mood: '平静', energy: 8, sym: [], trigger: '', diary: '按计划背完第一轮单词，傍晚去操场散了半小时步，状态挺踏实。' },
    { offset: -12, stress: 5, mood: '充实', energy: 7, sym: ['疲惫'], trigger: '', diary: '专业课真题做了两套，错题比上周少了一些，晚上稍微有点犯困。' },
    { offset: -11, stress: 3, mood: '平稳', energy: 8, sym: [], trigger: '', diary: '' },
    { offset: -10, stress: 6, mood: '紧张', energy: 6, sym: ['肩颈酸痛'], trigger: '周测排名波动', diary: '周测政治多选扣分有点多，后来把知识点重新理了一遍，心情稳了些。' },
    { offset: -9, stress: 7, mood: '焦虑', energy: 5, sym: ['失眠', '疲惫'], trigger: '模考数学卡壳', diary: '晚上躺下后一直在想那道没做出来的高数大题，快一点才睡着。' },
    { offset: -8, stress: 9, mood: '低落', energy: 3, sym: ['失眠', '心悸', '疲惫'], trigger: '模考成绩低于预期', diary: '模考分数比目标低了一大截，白天坐着一直看不进书，晚上打算早点睡调整一下。' },
    { offset: -7, stress: 7, mood: '紧绷', energy: 5, sym: ['早醒', '疲惫'], trigger: '复习进度滞后', diary: '醒得比平时早，和研友聊了半小时后把本周任务减掉了一部分，感觉轻松不少。' },
    { offset: -6, stress: 5, mood: '平静', energy: 6, sym: ['肩颈酸痛'], trigger: '', diary: '上午做了 4-7-8 呼吸练习，下午在图书馆专注度回来了。' },
    { offset: -5, stress: 4, mood: '充实', energy: 7, sym: [], trigger: '', diary: '' },
    { offset: -4, stress: 6, mood: '平稳', energy: 6, sym: ['疲惫'], trigger: '英语长难句刷题慢', diary: '整理了近五年的阅读生词本，虽然进度慢点，但至少弄懂了逻辑。' },
    { offset: -3, stress: 4, mood: '平静', energy: 8, sym: [], trigger: '', diary: '睡足了七个半小时，整个人清醒很多，今天把错题本清完了大半。' },
    { offset: -2, stress: 7, mood: '烦躁', energy: 5, sym: ['肩颈酸痛'], trigger: '自习室环境嘈杂', diary: '下午旁边一直有人来回走动有点烦躁，后来戴耳机听轻律钢琴才安静下来。' },
    { offset: -1, stress: 5, mood: '充实', energy: 7, sym: [], trigger: '', diary: '昨晚按时放下手机早睡，今天效率还不错，准备继续按自己节奏走。' },
  ]

  const checkins = seedCheckinSpecs.map((spec, idx) => ({
    id: idx + 1,
    checkin_date: offsetDate(spec.offset),
    stress_score: spec.stress,
    mood_tag: spec.mood,
    energy_score: spec.energy,
    somatic_symptoms: spec.sym,
    trigger_event: spec.trigger || null,
    mood_diary: spec.diary || null,
    created_at: offsetIso(spec.offset, 21, 10 + (idx % 40)),
  }))

  // 预置 2 条测评历史记录
  const assessments = [
    {
      id: 1,
      scale_id: 1,
      scale_code: 'PSS-10',
      scale_name: '感知压力量表（PSS-10）',
      total_score: 19,
      max_score: 40,
      warning_level: 1,
      level_name: '轻度关注',
      duration_seconds: 142,
      score_delta: null,
      crisis_triggered: false,
      report_summary: '近期存在一定备考压力积累，偶有时间紧迫或计划未完成带来的焦虑感。',
      advice_text: '建议将周计划拆解为可完成的小目标，减少盲目攀比，晚间睡前可配合 4-7-8 呼吸练习放松。',
      hotline_tip: null,
      ticket_no: null,
      action_checklist: buildActionChecklist(1),
      dimensions: [
        { name: '学业负荷', score: 64 },
        { name: '时间焦虑', score: 58 },
        { name: '躯体反应', score: 42 },
        { name: '社会支持', score: 68 },
        { name: '自我效能', score: 62 },
      ],
      created_at: offsetIso(-6, 20, 15),
    },
    {
      id: 2,
      scale_id: 2,
      scale_code: 'GAD-7',
      scale_name: '焦虑自评量表（GAD-7）',
      total_score: 7,
      max_score: 21,
      warning_level: 1,
      level_name: '轻度关注',
      duration_seconds: 96,
      score_delta: null,
      crisis_triggered: false,
      report_summary: '近两周偶有担心进度或模考波动引发的轻度紧绷感。',
      advice_text: '可把担心写进日常小记中区分“可控事项”与“不可控结果”，每天安排 10 分钟呼吸放松。',
      hotline_tip: null,
      ticket_no: null,
      action_checklist: buildActionChecklist(1),
      dimensions: [
        { name: '学业负荷', score: 56 },
        { name: '时间焦虑', score: 60 },
        { name: '躯体反应', score: 38 },
        { name: '社会支持', score: 70 },
        { name: '自我效能', score: 66 },
      ],
      created_at: offsetIso(-2, 19, 40),
    },
  ]

  // 预置近 10 天作息与学习数据
  const studySpecs = [
    { offset: -10, study: 8.5, sleep: 7.2, bed: '23:20', wake: '06:40', reg: 84, subj: '政治模考', score: 64, delta: null },
    { offset: -9, study: 9.2, sleep: 5.8, bed: '00:40', wake: '06:30', reg: 66, subj: '数学二', score: 88, delta: null },
    { offset: -8, study: 6.5, sleep: 5.5, bed: '01:05', wake: '06:35', reg: 58, subj: '英语一', score: 58, delta: -6 },
    { offset: -7, study: 7.0, sleep: 7.4, bed: '23:15', wake: '06:40', reg: 80, subj: '', score: null, delta: null },
    { offset: -6, study: 8.0, sleep: 7.6, bed: '23:00', wake: '06:35', reg: 88, subj: '', score: null, delta: null },
    { offset: -5, study: 8.8, sleep: 7.1, bed: '23:25', wake: '06:35', reg: 86, subj: '', score: null, delta: null },
    { offset: -4, study: 8.2, sleep: 6.9, bed: '23:40', wake: '06:35', reg: 82, subj: '', score: null, delta: null },
    { offset: -3, study: 9.0, sleep: 7.5, bed: '23:05', wake: '06:35', reg: 90, subj: '英语一', score: 65, delta: 7 },
    { offset: -2, study: 7.8, sleep: 6.6, bed: '23:55', wake: '06:30', reg: 76, subj: '', score: null, delta: null },
    { offset: -1, study: 8.4, sleep: 7.4, bed: '23:10', wake: '06:35', reg: 88, subj: '', score: null, delta: null },
  ]

  const studyLogs = studySpecs.map((s, idx) => ({
    id: idx + 1,
    log_date: offsetDate(s.offset),
    study_hours: s.study,
    sleep_hours: s.sleep,
    bed_time: s.bed,
    wake_time: s.wake,
    regularity_score: s.reg,
    mock_subject: s.subj || null,
    mock_score: s.score,
    mock_delta: s.delta,
    data_source: 'manual',
    data_source_label: '手动录入',
    created_at: offsetIso(s.offset, 22, 0),
  }))

  const resources = [
    {
      id: 1,
      resource_type: 'audio',
      resource_type_label: RESOURCE_TYPE_LABELS.audio,
      category: '呼吸舒缓',
      title: '考前 4-7-8 腹式呼吸伴奏（轻律钢琴）',
      summary: '柔和电钢琴配轻缓节拍纯音乐，适合午休切换或学习间隙放松肩颈。',
      content: '建议端坐或轻靠椅背，打开本页面上方“轻律钢琴”，音量保持在 30% 左右，跟随呼吸球完成 4 轮吸气 4 秒、屏息 7 秒、呼气 8 秒的腹式呼吸。',
      duration_minutes: 3,
      view_count: 128,
      is_recommended: true,
    },
    {
      id: 2,
      resource_type: 'audio',
      resource_type_label: RESOURCE_TYPE_LABELS.audio,
      category: '肌肉放松',
      title: '渐进式肌肉放松助眠伴奏（海畔钢琴）',
      summary: '安静钢琴旋律配柔和海岸氛围，适合睡前卸下长时间久坐带来的紧绷感。',
      content: '平躺或半靠后播放“海畔钢琴”，从双拳、耸肩、眉心到小腿依次轻柔收紧 5 秒再缓缓松开 10 秒，感受身体的沉落感。',
      duration_minutes: 5,
      view_count: 96,
      is_recommended: true,
    },
    {
      id: 3,
      resource_type: 'exercise',
      resource_type_label: RESOURCE_TYPE_LABELS.exercise,
      category: '认知重构',
      title: '模考波动后的三步复盘法',
      summary: '把“我考不上了”的泛化评价拆解成具体可修正的知识点漏洞。',
      content: '第一步：写下令你最焦虑的一个事实（例如“高数某题型丢分”）；\n第二步：区分可控项与不可控项；\n第三步：为明天安排 1 个 30 分钟以内就能完成的小补弱练习。',
      duration_minutes: 10,
      view_count: 84,
      is_recommended: false,
    },
    {
      id: 4,
      resource_type: 'article',
      resource_type_label: RESOURCE_TYPE_LABELS.article,
      category: '作息管理',
      title: '为什么熬夜赶进度反而降低记忆效率？',
      summary: '了解睡眠周期如何巩固日间背诵内容，建立更可持续的备考作息。',
      content: '白天高强度复习依赖海马体的临时编码，而夜间深度睡眠与快速眼动期负责将知识整理进长期记忆。长期压缩睡眠至 6 小时以下，不仅拉长复习耗时，还会放大次日的焦虑反应。',
      duration_minutes: 4,
      view_count: 152,
      is_recommended: false,
    },
    {
      id: 5,
      resource_type: 'article',
      resource_type_label: RESOURCE_TYPE_LABELS.article,
      category: '考场应对',
      title: '备考倦怠期如何重启复习节奏',
      summary: '当连续几天看不进书时，用“低阻力启动”替代苛刻的自我指责。',
      content: '倦怠期通常意味着心理能量透支而非懒惰。试着把目标降到“只坐下来读 10 分钟错题”或“完成 10 个单词”，一旦迈过启动阻力，恢复节奏往往比硬扛更快。',
      duration_minutes: 5,
      view_count: 113,
      is_recommended: false,
    },
    {
      id: 6,
      resource_type: 'hotline',
      resource_type_label: RESOURCE_TYPE_LABELS.hotline,
      category: '紧急援助',
      title: '全国统一心理援助热线与公益通道',
      summary: '24 小时免费、保密的专业心理倾听与危机支持资源。',
      content: '全国统一心理援助热线：12356\n希望 24 热线：400-161-9995\n北京心理危机研究与干预中心：010-82951332\n\n当情绪持续低落或感到难以独自承受时，及时拨打电话与专业人员交流会很有帮助。',
      duration_minutes: 0,
      view_count: 67,
      is_recommended: false,
    },
  ]

  const practices = [
    {
      id: 1,
      resource_id: 1,
      resource_title: '考前 4-7-8 腹式呼吸伴奏（轻律钢琴）',
      completed_minutes: 3,
      mood_after_score: 7,
      note: '呼吸放缓，肩颈放松了些',
      created_at: offsetIso(-3, 21, 50),
    },
    {
      id: 2,
      resource_id: 2,
      resource_title: '渐进式肌肉放松助眠伴奏（海畔钢琴）',
      completed_minutes: 5,
      mood_after_score: 8,
      note: '睡前听着音乐入睡变快了',
      created_at: offsetIso(-1, 22, 45),
    },
  ]

  const schedules = [
    {
      id: 1,
      schedule_date: offsetDate(2),
      start_time: '14:00',
      end_time: '14:50',
      counselor_name: '林老师',
      title_specialty: '考前焦虑疏导与时间管理',
      consult_mode: 'online',
      consult_mode_label: CONSULT_MODE_LABELS.online,
      location: '线上会议室（预约确认后发送链接）',
      max_quota: 2,
      booked_count: 1,
      remaining_quota: 1,
    },
    {
      id: 2,
      schedule_date: offsetDate(3),
      start_time: '16:00',
      end_time: '16:50',
      counselor_name: '陈老师',
      title_specialty: '睡眠改善与倦怠恢复',
      consult_mode: 'offline',
      consult_mode_label: CONSULT_MODE_LABELS.offline,
      location: '学生活动中心 302 室',
      max_quota: 1,
      booked_count: 0,
      remaining_quota: 1,
    },
    {
      id: 3,
      schedule_date: offsetDate(5),
      start_time: '19:00',
      end_time: '19:50',
      counselor_name: '林老师',
      title_specialty: '模考心态调整与自我效能提升',
      consult_mode: 'online',
      consult_mode_label: CONSULT_MODE_LABELS.online,
      location: '线上会议室（预约确认后发送链接）',
      max_quota: 2,
      booked_count: 0,
      remaining_quota: 2,
    },
  ]

  const messages = [
    {
      id: 1,
      title: '欢迎使用离线体验版',
      content: '当前为纯前端独立模式，已内置近两周示例打卡与测评记录；你的所有新增修改仅保存在当前浏览器本地。',
      is_read: false,
      created_at: offsetIso(-1, 9, 0),
    },
    {
      id: 2,
      title: '自助放松训练已更新',
      content: '“放松训练”页已接入两首本地舒缓纯音乐（默认音量 30%），可配合 4-7-8 呼吸球使用。',
      is_read: false,
      created_at: offsetIso(0, 8, 30),
    },
  ]

  return {
    accounts: [defaultAccount],
    currentUsername: 'student',
    checkins,
    assessments,
    studyLogs,
    resources,
    practices,
    schedules,
    appointments: [],
    messages,
    nextIds: {
      account: 2,
      checkin: checkins.length + 1,
      assessment: assessments.length + 1,
      studyLog: studyLogs.length + 1,
      practice: practices.length + 1,
      appointment: 1,
    },
  }
}

function loadDb() {
  try {
    const raw = localStorage.getItem(DB_STORAGE_KEY)
    if (raw) {
      const parsed = JSON.parse(raw)
      if (parsed && Array.isArray(parsed.checkins) && Array.isArray(parsed.accounts)) {
        return parsed
      }
    }
  } catch {
    // 损坏时重新初始化示例数据
  }
  const fresh = createInitialDb()
  saveDb(fresh)
  return fresh
}

function saveDb(db) {
  try {
    localStorage.setItem(DB_STORAGE_KEY, JSON.stringify(db))
  } catch {
    // 隐私模式或存储配额受限时忽略写入失败
  }
}

function getCurrentAccount(db) {
  return db.accounts.find((a) => a.username === db.currentUsername) || db.accounts[0]
}

function computeSymptomStats(checkins) {
  const counts = {}
  checkins.slice(-30).forEach((c) => {
    ;(c.somatic_symptoms || []).forEach((s) => {
      counts[s] = (counts[s] || 0) + 1
    })
  })
  return Object.entries(counts)
    .map(([name, count]) => ({ name, count }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 8)
}

function computeCheckinTrend14d(checkins) {
  const byDate = new Map()
  checkins.forEach((c) => {
    byDate.set(c.checkin_date, c)
  })
  return Array.from(byDate.values())
    .sort((a, b) => a.checkin_date.localeCompare(b.checkin_date))
    .slice(-14)
    .map((c) => ({
      date: c.checkin_date,
      stress_score: c.stress_score,
      energy_score: c.energy_score,
      mood_tag: c.mood_tag,
    }))
}

function computePortrait(db) {
  const sortedCheckins = [...db.checkins].sort((a, b) =>
    a.checkin_date.localeCompare(b.checkin_date),
  )
  const recent = sortedCheckins.slice(-14)
  const avgStress = recent.length
    ? recent.reduce((s, r) => s + Number(r.stress_score || 5), 0) / recent.length
    : 5
  const avgEnergy = recent.length
    ? recent.reduce((s, r) => s + Number(r.energy_score || 6), 0) / recent.length
    : 6
  const symTotal = recent.reduce((s, r) => s + (r.somatic_symptoms?.length || 0), 0)

  const recentLogs = [...db.studyLogs].slice(-7)
  const avgSleep = recentLogs.length
    ? recentLogs.reduce((s, r) => s + Number(r.sleep_hours || 7), 0) / recentLogs.length
    : 7
  const avgStudy = recentLogs.length
    ? recentLogs.reduce((s, r) => s + Number(r.study_hours || 8), 0) / recentLogs.length
    : 8

  const latestAssessment = db.assessments[db.assessments.length - 1]
  const assessmentRatio = latestAssessment
    ? latestAssessment.total_score /
      (SCALES_CATALOG.find((s) => s.id === latestAssessment.scale_id)?.max_score || 40)
    : 0.42

  const clamp100 = (n) => Math.round(Math.max(10, Math.min(98, n)) * 10) / 10

  const dimAcademic = clamp100(avgStudy * 6.5 + assessmentRatio * 28)
  const dimTimeAnxiety = clamp100(avgStress * 7.2 + assessmentRatio * 34)
  const dimSomatic = clamp100(Math.max(0, 7.5 - avgSleep) * 16 + symTotal * 5 + 18)
  const dimSelfEfficacy = clamp100(avgEnergy * 8.6 + 10)
  const dimSocialSupport = clamp100(62 + (avgEnergy - 5) * 4 - (avgStress >= 8 ? 8 : 0))

  const overallScore = Math.round(
    Math.max(
      12,
      Math.min(
        98,
        dimAcademic * 0.25 +
          dimTimeAnxiety * 0.3 +
          dimSomatic * 0.2 +
          (100 - dimSelfEfficacy) * 0.15 +
          (100 - dimSocialSupport) * 0.1,
      ),
    ),
  )

  const warningLevel = overallScore >= 85 ? 3 : overallScore >= 75 ? 2 : overallScore >= 60 ? 1 : 0
  const tagDetails = []
  if (dimTimeAnxiety >= 60) {
    tagDetails.push({ name: '时间紧迫感', category_label: '认知', description: '近期对复习进度与剩余时间较为敏感。', risk_hint_level: 1 })
  }
  if (dimSomatic >= 55) {
    tagDetails.push({ name: '睡眠波动', category_label: '作息', description: '近期睡眠时长偏少或有疲惫/失眠反应。', risk_hint_level: 2 })
  }
  if (dimSelfEfficacy >= 60) {
    tagDetails.push({ name: '执行力在线', category_label: '优势', description: '近期精力水平良好，能按计划推进任务。', risk_hint_level: 0 })
  }
  if (!tagDetails.length) {
    tagDetails.push({ name: '节奏平稳', category_label: '状态', description: '各项指标处于相对均衡区间。', risk_hint_level: 0 })
  }

  const latestSnapshot = {
    snapshot_date: offsetDate(0),
    overall_score: overallScore,
    warning_level: warningLevel,
    warning_label: WARNING_LABELS[warningLevel],
    dimensions: [
      { key: 'dim_academic_load', name: '学业负荷', value: dimAcademic },
      { key: 'dim_time_anxiety', name: '时间焦虑', value: dimTimeAnxiety },
      { key: 'dim_somatic', name: '躯体反应', value: dimSomatic },
      { key: 'dim_social_support', name: '社会支持', value: dimSocialSupport },
      { key: 'dim_self_efficacy', name: '自我效能', value: dimSelfEfficacy },
    ],
    tag_details: tagDetails,
    summary_note: `近 14 天平均主观压力 ${avgStress.toFixed(1)}/10，平均精力 ${avgEnergy.toFixed(1)}/10（离线本地测算）。`,
  }

  const previousSnapshot = {
    snapshot_date: offsetDate(-7),
    dimensions: [
      { key: 'dim_academic_load', name: '学业负荷', value: clamp100(dimAcademic + 4) },
      { key: 'dim_time_anxiety', name: '时间焦虑', value: clamp100(dimTimeAnxiety + 6) },
      { key: 'dim_somatic', name: '躯体反应', value: clamp100(dimSomatic + 5) },
      { key: 'dim_social_support', name: '社会支持', value: clamp100(dimSocialSupport - 3) },
      { key: 'dim_self_efficacy', name: '自我效能', value: clamp100(dimSelfEfficacy - 5) },
    ],
  }

  return {
    latest: latestSnapshot,
    previous: previousSnapshot,
    suggestions: buildActionChecklist(warningLevel),
    hotline_tip:
      warningLevel >= 3
        ? '当前综合压力指数较高，建议优先保证休息并联系家人、老师或拨打 12356 全国心理援助热线。'
        : null,
  }
}

function buildTrends(db, rangeKey) {
  const days = rangeKey === '7d' ? 7 : rangeKey === 'all' ? 60 : 30
  const cutoff = offsetDate(-days)
  const logByDate = new Map(db.studyLogs.map((l) => [l.log_date, l]))
  const filtered = [...db.checkins]
    .filter((c) => rangeKey === 'all' || c.checkin_date >= cutoff)
    .sort((a, b) => a.checkin_date.localeCompare(b.checkin_date))

  const series = filtered.map((c) => {
    const log = logByDate.get(c.checkin_date)
    const stressPct = c.stress_score * 10
    const overall = Math.min(
      98,
      Math.max(15, Math.round(stressPct * 0.72 + (10 - c.energy_score) * 2.8 + (log && log.sleep_hours < 6 ? 8 : 0))),
    )
    return {
      date: c.checkin_date,
      overall_score: overall,
      checkin_stress_pct: stressPct,
      mock_event: log?.mock_subject ? { subject: log.mock_subject, score: log.mock_score } : null,
    }
  })

  // 计算连续上升天数
  let riseDays = 0
  for (let i = series.length - 1; i > 0; i -= 1) {
    if (series[i].overall_score > series[i - 1].overall_score) riseDays += 1
    else break
  }

  const latestLevel = series.length
    ? series[series.length - 1].overall_score >= 85
      ? 3
      : series[series.length - 1].overall_score >= 75
        ? 2
        : series[series.length - 1].overall_score >= 60
          ? 1
          : 0
    : 0

  const stageAlerts = filtered
    .filter((c) => c.stress_score >= 7)
    .slice(-5)
    .reverse()
    .map((c) => ({
      date: c.checkin_date,
      warning_level: c.stress_score >= 9 ? 3 : 2,
      warning_label: WARNING_LABELS[c.stress_score >= 9 ? 3 : 2],
      title: c.trigger_event ? `触发因素：${c.trigger_event}` : `主观压力记录 ${c.stress_score} 分`,
      detail: c.mood_diary || `当日心情「${c.mood_tag}」，精力 ${c.energy_score}/10。`,
    }))

  const account = getCurrentAccount(db)
  return {
    stage_banner: {
      prep_stage_label: PREP_STAGE_LABELS[account.prep_stage] || '中期复习',
      level: latestLevel,
      consecutive_rise_days: riseDays,
      risk_tip:
        latestLevel >= 2
          ? '近期压力曲线出现阶段性波动，建议适度下调任务密度并配合放松练习。'
          : '近期整体压力趋势处于可控区间，保持规律作息与周期性复盘即可。',
    },
    series,
    stage_alerts: stageAlerts,
  }
}

function buildStudyLogsPayload(db, page = 1, pageSize = 10) {
  const sorted = [...db.studyLogs].sort((a, b) => b.log_date.localeCompare(a.log_date))
  const start = (page - 1) * pageSize
  const paged = sorted.slice(start, start + pageSize)
  const recent = sorted.slice(0, 14)
  const avg = (arr, key) =>
    arr.length ? Number((arr.reduce((s, x) => s + Number(x[key] || 0), 0) / arr.length).toFixed(1)) : 0
  const latestMock = sorted.find((r) => r.mock_subject && r.mock_score !== null) || null

  return {
    items: paged,
    total: sorted.length,
    summary: {
      avg_study_hours: avg(recent, 'study_hours'),
      avg_sleep_hours: avg(recent, 'sleep_hours'),
      avg_regularity: Math.round(avg(recent, 'regularity_score')),
      latest_mock: latestMock,
    },
    trend_14d: [...recent].reverse().map((r) => ({
      date: r.log_date,
      study_hours: r.study_hours,
      sleep_hours: r.sleep_hours,
      regularity_score: r.regularity_score,
    })),
  }
}

function parseBody(raw) {
  if (!raw) return {}
  if (typeof raw === 'string') {
    try {
      return JSON.parse(raw)
    } catch {
      return {}
    }
  }
  return raw
}

function okResponse(config, data, message = 'ok') {
  return {
    data: {
      code: 200,
      message,
      data,
      timestamp: Date.now(),
    },
    status: 200,
    statusText: 'OK',
    headers: {},
    config,
  }
}

function errorResponse(config, status, message) {
  const err = new Error(message)
  err.response = {
    status,
    data: { code: status, message, data: null, timestamp: Date.now() },
    config,
  }
  return Promise.reject(err)
}

function matchPath(url, pattern) {
  const regexStr = pattern.replace(/:[^/]+/g, '([^/]+)')
  const match = url.match(new RegExp(`^${regexStr}$`))
  return match ? match.slice(1) : null
}

/** 构造可供 Axios 使用的独立模式本地适配器 */
export function standaloneAdapter(config) {
  const method = (config.method || 'get').toLowerCase()
  const rawUrl = (config.url || '').replace(/^\/api\/v1/, '').split('?')[0]
  const path = rawUrl.startsWith('/') ? rawUrl : `/${rawUrl}`
  const params = config.params || {}
  const body = parseBody(config.data)
  const db = loadDb()

  // ==================== 认证与个人档案 ====================
  if (method === 'post' && path === '/auth/login') {
    const username = String(body.username || '').trim()
    const password = String(body.password || '')
    if (!username || !password) {
      return errorResponse(config, 400, '请输入账号和密码')
    }
    const account = db.accounts.find((a) => a.username === username)
    if (!account) {
      if (username === 'counselor' || username === 'admin') {
        return errorResponse(config, 403, '当前为纯前端离线体验版，仅开放考生端功能')
      }
      return errorResponse(config, 401, '账号不存在（体验账号：student / 123456）')
    }
    if (account.password_plain !== password) {
      return errorResponse(config, 401, '密码错误（默认演示密码为 123456）')
    }
    db.currentUsername = account.username
    saveDb(db)
    return Promise.resolve(
      okResponse(config, {
        access_token: `${TOKEN_PREFIX}${account.username}`,
        user: formatUserProfile(account),
      }),
    )
  }

  if (method === 'post' && path === '/auth/register') {
    const username = String(body.username || '').trim()
    if (username.length < 3) {
      return errorResponse(config, 400, '账号至少需要 3 个字符')
    }
    if (db.accounts.some((a) => a.username === username)) {
      return errorResponse(config, 400, '该账号已存在，请更换其他账号')
    }
    const nextAccount = {
      id: db.nextIds.account++,
      username,
      password_plain: String(body.password || '123456'),
      nickname: body.real_name || username,
      real_name: body.real_name || username,
      phone: body.phone || '',
      exam_type: body.exam_type || 'postgraduate',
      prep_stage: body.prep_stage || 'early',
      target_exam_date: offsetDate(120),
      privacy_level: body.privacy_level ?? 1,
      emergency_contact_name: '',
      emergency_contact_phone: '',
    }
    db.accounts.push(nextAccount)
    saveDb(db)
    return Promise.resolve(okResponse(config, formatUserProfile(nextAccount), '注册成功'))
  }

  if (method === 'get' && path === '/auth/me') {
    return Promise.resolve(okResponse(config, formatUserProfile(getCurrentAccount(db))))
  }

  if (method === 'put' && path === '/auth/privacy') {
    const acc = getCurrentAccount(db)
    acc.privacy_level = Number(body.privacy_level ?? acc.privacy_level)
    saveDb(db)
    return Promise.resolve(okResponse(config, formatUserProfile(acc)))
  }

  if (method === 'put' && path === '/auth/profile') {
    const acc = getCurrentAccount(db)
    if (body.nickname !== undefined) acc.nickname = body.nickname
    if (body.exam_type) acc.exam_type = body.exam_type
    if (body.prep_stage) acc.prep_stage = body.prep_stage
    if (body.target_exam_date !== undefined) acc.target_exam_date = body.target_exam_date
    if (body.phone) acc.phone = body.phone
    if (body.emergency_contact_name) acc.emergency_contact_name = body.emergency_contact_name
    if (body.emergency_contact_phone) acc.emergency_contact_phone = body.emergency_contact_phone
    saveDb(db)
    return Promise.resolve(okResponse(config, formatUserProfile(acc)))
  }

  if (method === 'post' && path === '/auth/logout') {
    return Promise.resolve(okResponse(config, { ok: true }))
  }

  // ==================== 站内消息 ====================
  if (method === 'get' && path === '/messages') {
    const unread = db.messages.filter((m) => !m.is_read).length
    return Promise.resolve(okResponse(config, { items: db.messages, unread_count: unread }))
  }

  const msgMatch = matchPath(path, '/messages/:id/read')
  if (method === 'patch' && msgMatch) {
    const target = db.messages.find((m) => String(m.id) === msgMatch[0])
    if (target) target.is_read = true
    saveDb(db)
    return Promise.resolve(okResponse(config, { ok: true }))
  }

  if (method === 'post' && path === '/messages/read-all') {
    db.messages.forEach((m) => {
      m.is_read = true
    })
    saveDb(db)
    return Promise.resolve(okResponse(config, { ok: true }))
  }

  // ==================== 压力打卡与回顾小记 ====================
  if (method === 'get' && path === '/student/checkins') {
    let list = [...db.checkins].sort((a, b) => b.checkin_date.localeCompare(a.checkin_date))
    const todayKey = offsetDate(0)
    const todayCheckin = list.find((c) => c.checkin_date === todayKey) || null

    if (params.mood_tag) {
      list = list.filter((c) => c.mood_tag === params.mood_tag)
    }
    if (params.start_date) {
      list = list.filter((c) => c.checkin_date >= params.start_date)
    }
    if (params.end_date) {
      list = list.filter((c) => c.checkin_date <= params.end_date)
    }
    const page = Number(params.page || 1)
    const pageSize = Number(params.page_size || 10)
    const start = (page - 1) * pageSize
    return Promise.resolve(
      okResponse(config, {
        items: list.slice(start, start + pageSize),
        total: list.length,
        today_checkin: todayCheckin,
        trend_14d: computeCheckinTrend14d(db.checkins),
        symptom_stats: computeSymptomStats(db.checkins),
      }),
    )
  }

  if (method === 'post' && path === '/student/checkins') {
    const dateKey = body.checkin_date || offsetDate(0)
    const existing = db.checkins.find((c) => c.checkin_date === dateKey)
    let saved
    if (existing) {
      Object.assign(existing, {
        stress_score: Number(body.stress_score ?? existing.stress_score),
        mood_tag: body.mood_tag || existing.mood_tag,
        energy_score: Number(body.energy_score ?? existing.energy_score),
        somatic_symptoms: Array.isArray(body.somatic_symptoms) ? body.somatic_symptoms : [],
        trigger_event: body.trigger_event || null,
        mood_diary: body.mood_diary || null,
      })
      saved = existing
    } else {
      saved = {
        id: db.nextIds.checkin++,
        checkin_date: dateKey,
        stress_score: Number(body.stress_score ?? 5),
        mood_tag: body.mood_tag || '平静',
        energy_score: Number(body.energy_score ?? 6),
        somatic_symptoms: Array.isArray(body.somatic_symptoms) ? body.somatic_symptoms : [],
        trigger_event: body.trigger_event || null,
        mood_diary: body.mood_diary || null,
        created_at: formatIsoNow(),
      }
      db.checkins.push(saved)
    }
    saveDb(db)
    const careHint =
      saved.stress_score >= 9
        ? '最近压力分值较高，建议先给自己留一点休息时间；如需帮助可拨打 12356。'
        : null
    return Promise.resolve(okResponse(config, { ...saved, care_hint: careHint }))
  }

  const checkinIdMatch = matchPath(path, '/student/checkins/:id')
  if (method === 'put' && checkinIdMatch) {
    const idx = db.checkins.findIndex((c) => String(c.id) === checkinIdMatch[0])
    if (idx < 0) return errorResponse(config, 404, '记录不存在')
    const updated = {
      ...db.checkins[idx],
      stress_score: Number(body.stress_score ?? db.checkins[idx].stress_score),
      mood_tag: body.mood_tag || db.checkins[idx].mood_tag,
      energy_score: Number(body.energy_score ?? db.checkins[idx].energy_score),
      somatic_symptoms: Array.isArray(body.somatic_symptoms) ? body.somatic_symptoms : [],
      trigger_event: body.trigger_event || null,
      mood_diary: body.mood_diary || null,
    }
    db.checkins[idx] = updated
    saveDb(db)
    return Promise.resolve(okResponse(config, updated))
  }

  if (method === 'delete' && checkinIdMatch) {
    db.checkins = db.checkins.filter((c) => String(c.id) !== checkinIdMatch[0])
    saveDb(db)
    return Promise.resolve(okResponse(config, { ok: true }))
  }

  // ==================== 心理量表测评与报告 ====================
  if (method === 'get' && path === '/student/scales') {
    const items = SCALES_CATALOG.map((scale) => {
      const records = db.assessments
        .filter((a) => a.scale_id === scale.id)
        .sort((a, b) => b.created_at.localeCompare(a.created_at))
      return {
        id: scale.id,
        scale_code: scale.scale_code,
        scale_name: scale.scale_name,
        category_label: scale.category_label,
        version: scale.version,
        estimate_minutes: scale.estimate_minutes,
        min_score: scale.min_score,
        max_score: scale.max_score,
        question_count: scale.questions.length,
        description: scale.description,
        last_record: records[0] || null,
      }
    })
    return Promise.resolve(okResponse(config, { items }))
  }

  const scaleDetailMatch = matchPath(path, '/student/scales/:id')
  if (method === 'get' && scaleDetailMatch) {
    const scale = SCALES_CATALOG.find((s) => String(s.id) === scaleDetailMatch[0])
    if (!scale) return errorResponse(config, 404, '未找到该量表')
    return Promise.resolve(
      okResponse(config, {
        scale: {
          id: scale.id,
          scale_code: scale.scale_code,
          scale_name: scale.scale_name,
          description: scale.description,
          min_score: scale.min_score,
          max_score: scale.max_score,
        },
        questions: scale.questions,
      }),
    )
  }

  const scaleSubmitMatch = matchPath(path, '/student/scales/:id/submit')
  if (method === 'post' && scaleSubmitMatch) {
    const scale = SCALES_CATALOG.find((s) => String(s.id) === scaleSubmitMatch[0])
    if (!scale) return errorResponse(config, 404, '未找到该量表')
    const ans = body.answers || {}
    let totalScore = 0
    scale.questions.forEach((q) => {
      const raw = Number(ans[String(q.question_no)] ?? 0)
      totalScore += scale.reverse_nos.includes(q.question_no) ? 4 - raw : raw
    })
    const norm = scale.norms.find((n) => totalScore >= n.min && totalScore <= n.max) || scale.norms[0]
    const prev = db.assessments
      .filter((a) => a.scale_id === scale.id)
      .sort((a, b) => b.created_at.localeCompare(a.created_at))[0]
    const ratio = scale.max_score > 0 ? totalScore / scale.max_score : 0.4
    const clamp = (v) => Math.round(Math.max(15, Math.min(96, v)))
    const report = {
      id: db.nextIds.assessment++,
      scale_id: scale.id,
      scale_code: scale.scale_code,
      scale_name: scale.scale_name,
      total_score: totalScore,
      max_score: scale.max_score,
      warning_level: norm.warning_level,
      level_name: norm.level_name,
      duration_seconds: Number(body.duration_seconds || 60),
      score_delta: prev ? totalScore - prev.total_score : null,
      crisis_triggered: norm.warning_level >= 3,
      report_summary: norm.summary,
      advice_text: norm.advice,
      hotline_tip:
        norm.warning_level >= 3
          ? '请及时联系专业心理咨询师或拨打 24 小时免费心理援助热线：12356 / 400-161-9995。'
          : null,
      ticket_no: null,
      action_checklist: buildActionChecklist(norm.warning_level),
      dimensions: [
        { name: '学业负荷', score: clamp(ratio * 85 + 22) },
        { name: '时间焦虑', score: clamp(ratio * 92 + 16) },
        { name: '躯体反应', score: clamp(ratio * 74 + 14) },
        { name: '社会支持', score: clamp(82 - ratio * 28) },
        { name: '自我效能', score: clamp(84 - ratio * 38) },
      ],
      created_at: formatIsoNow(),
    }
    db.assessments.push(report)
    saveDb(db)
    return Promise.resolve(okResponse(config, report))
  }

  if (method === 'get' && path === '/student/assessments') {
    const sorted = [...db.assessments].sort((a, b) => b.created_at.localeCompare(a.created_at))
    const page = Number(params.page || 1)
    const pageSize = Number(params.page_size || 10)
    const start = (page - 1) * pageSize
    return Promise.resolve(
      okResponse(config, {
        items: sorted.slice(start, start + pageSize),
        total: sorted.length,
      }),
    )
  }

  const reportMatch = matchPath(path, '/student/assessments/:id/report')
  if (method === 'get' && reportMatch) {
    const item = db.assessments.find((a) => String(a.id) === reportMatch[0])
    if (!item) return errorResponse(config, 404, '未找到测评报告')
    return Promise.resolve(okResponse(config, item))
  }

  // ==================== 画像与趋势 ====================
  if (method === 'get' && path === '/demo/student/overview') {
    return Promise.resolve(
      okResponse(config, {
        checkin_trend: computeCheckinTrend14d(db.checkins).slice(-7),
        messages: db.messages.slice(0, 5),
      }),
    )
  }

  if (method === 'get' && path === '/student/profile') {
    return Promise.resolve(okResponse(config, computePortrait(db)))
  }

  if (method === 'post' && path === '/student/profile/recompute') {
    return Promise.resolve(okResponse(config, computePortrait(db)))
  }

  if (method === 'get' && path === '/student/trends') {
    return Promise.resolve(okResponse(config, buildTrends(db, params.range || '30d')))
  }

  // ==================== 作息与学习记录 ====================
  if (method === 'get' && path === '/student/study-logs') {
    return Promise.resolve(
      okResponse(config, buildStudyLogsPayload(db, Number(params.page || 1), Number(params.page_size || 10))),
    )
  }

  if (method === 'post' && path === '/student/study-logs') {
    const dateKey = body.log_date || offsetDate(0)
    const existing = db.studyLogs.find((r) => r.log_date === dateKey)
    const regScore =
      body.regularity_score !== null && body.regularity_score !== undefined
        ? Number(body.regularity_score)
        : Math.max(40, Math.min(98, Math.round(70 + (Number(body.sleep_hours || 7) - 6) * 8)))
    const entry = {
      id: existing ? existing.id : db.nextIds.studyLog++,
      log_date: dateKey,
      study_hours: Number(body.study_hours || 0),
      sleep_hours: Number(body.sleep_hours || 0),
      bed_time: body.bed_time || null,
      wake_time: body.wake_time || null,
      regularity_score: regScore,
      mock_subject: body.mock_subject || null,
      mock_score: body.mock_score ?? null,
      mock_delta: body.mock_delta ?? null,
      data_source: 'manual',
      data_source_label: '手动录入',
      created_at: formatIsoNow(),
    }
    if (existing) {
      Object.assign(existing, entry)
    } else {
      db.studyLogs.push(entry)
    }
    saveDb(db)
    return Promise.resolve(okResponse(config, entry))
  }

  const studyLogMatch = matchPath(path, '/student/study-logs/:id')
  if (method === 'put' && studyLogMatch) {
    const idx = db.studyLogs.findIndex((r) => String(r.id) === studyLogMatch[0])
    if (idx < 0) return errorResponse(config, 404, '作息记录不存在')
    db.studyLogs[idx] = {
      ...db.studyLogs[idx],
      study_hours: Number(body.study_hours ?? db.studyLogs[idx].study_hours),
      sleep_hours: Number(body.sleep_hours ?? db.studyLogs[idx].sleep_hours),
      bed_time: body.bed_time ?? db.studyLogs[idx].bed_time,
      wake_time: body.wake_time ?? db.studyLogs[idx].wake_time,
      regularity_score: body.regularity_score ?? db.studyLogs[idx].regularity_score,
      mock_subject: body.mock_subject ?? null,
      mock_score: body.mock_score ?? null,
      mock_delta: body.mock_delta ?? null,
    }
    saveDb(db)
    return Promise.resolve(okResponse(config, db.studyLogs[idx]))
  }

  if (method === 'delete' && studyLogMatch) {
    db.studyLogs = db.studyLogs.filter((r) => String(r.id) !== studyLogMatch[0])
    saveDb(db)
    return Promise.resolve(okResponse(config, { ok: true }))
  }

  if (method === 'post' && path === '/student/study-logs/import-csv') {
    const file = config.data instanceof FormData ? config.data.get('file') : null
    if (!file || typeof file.text !== 'function') {
      return Promise.resolve(
        okResponse(config, { total_rows: 0, success_count: 0, failed_count: 0, errors: [] }),
      )
    }
    return file.text().then((text) => {
      const lines = text.split(/\r?\n/).map((l) => l.trim()).filter(Boolean)
      const errors = []
      let success = 0
      lines.slice(1).forEach((line, i) => {
        const cols = line.split(',').map((c) => c.trim())
        if (cols.length < 3 || !/^\d{4}-\d{2}-\d{2}$/.test(cols[0])) {
          errors.push({ row: i + 2, reason: '日期格式或必填列不正确（需要 YYYY-MM-DD,学习时长,睡眠时长）' })
          return
        }
        db.studyLogs.push({
          id: db.nextIds.studyLog++,
          log_date: cols[0],
          study_hours: Number(cols[1]) || 0,
          sleep_hours: Number(cols[2]) || 0,
          bed_time: cols[3] || null,
          wake_time: cols[4] || null,
          regularity_score: 80,
          mock_subject: cols[5] || null,
          mock_score: cols[6] ? Number(cols[6]) : null,
          mock_delta: null,
          data_source: 'import',
          data_source_label: 'CSV导入',
          created_at: formatIsoNow(),
        })
        success += 1
      })
      saveDb(db)
      return okResponse(config, {
        total_rows: Math.max(0, lines.length - 1),
        success_count: success,
        failed_count: errors.length,
        errors,
      })
    })
  }

  // ==================== 自助调适资源与放松训练 ====================
  if (method === 'get' && path === '/student/resources') {
    const typeFilter = params.resource_type
    const items = typeFilter
      ? db.resources.filter((r) => r.resource_type === typeFilter)
      : db.resources
    return Promise.resolve(
      okResponse(config, {
        items,
        matched_tags: ['睡眠波动', '呼吸舒缓'],
      }),
    )
  }

  if (method === 'get' && path === '/student/practices') {
    const totalMinutes = db.practices.reduce((s, p) => s + Number(p.completed_minutes || 0), 0)
    return Promise.resolve(
      okResponse(config, {
        items: [...db.practices].sort((a, b) => b.created_at.localeCompare(a.created_at)),
        total_count: db.practices.length,
        total_minutes: totalMinutes,
      }),
    )
  }

  const practiceMatch = matchPath(path, '/student/resources/:id/practice')
  if (method === 'post' && practiceMatch) {
    const res = db.resources.find((r) => String(r.id) === practiceMatch[0])
    if (res) res.view_count += 1
    const entry = {
      id: db.nextIds.practice++,
      resource_id: res ? res.id : Number(practiceMatch[0]),
      resource_title: res ? res.title : '放松练习',
      completed_minutes: Number(body.completed_minutes || 5),
      mood_after_score: Number(body.mood_after_score || 7),
      note: body.note || '',
      created_at: formatIsoNow(),
    }
    db.practices.push(entry)
    saveDb(db)
    return Promise.resolve(okResponse(config, entry))
  }

  // ==================== 咨询预约与排班 ====================
  if (method === 'get' && path === '/schedules') {
    const items = params.only_open
      ? db.schedules.filter((s) => s.remaining_quota > 0)
      : db.schedules
    return Promise.resolve(okResponse(config, { items }))
  }

  if (method === 'get' && path === '/appointments') {
    return Promise.resolve(okResponse(config, { items: db.appointments }))
  }

  if (method === 'post' && path === '/appointments') {
    const sched = db.schedules.find((s) => Number(s.id) === Number(body.schedule_id))
    if (!sched || sched.remaining_quota <= 0) {
      return errorResponse(config, 400, '该时段名额已满，请选择其他时段')
    }
    if (db.appointments.some((a) => a.schedule_date === sched.schedule_date && a.status <= 1)) {
      return errorResponse(config, 400, '每人每日限约 1 次，如需调整请使用改期功能')
    }
    sched.remaining_quota -= 1
    sched.booked_count += 1
    const appt = {
      id: db.nextIds.appointment++,
      schedule_id: sched.id,
      schedule_date: sched.schedule_date,
      time_slot: `${sched.start_time}-${sched.end_time}`,
      counselor_name: sched.counselor_name,
      consult_mode_label: sched.consult_mode_label,
      location: sched.location,
      status: 0,
      status_label: APPT_STATUS_LABELS[0],
      student_note: body.student_note || '',
      created_at: formatIsoNow(),
    }
    db.appointments.push(appt)
    saveDb(db)
    return Promise.resolve(okResponse(config, appt))
  }

  const reschedMatch = matchPath(path, '/appointments/:id/reschedule')
  if (method === 'post' && reschedMatch) {
    const appt = db.appointments.find((a) => String(a.id) === reschedMatch[0])
    const targetSched = db.schedules.find((s) => Number(s.id) === Number(body.new_schedule_id))
    if (!appt || !targetSched || targetSched.remaining_quota <= 0) {
      return errorResponse(config, 400, '目标时段不可用，请刷新后重试')
    }
    const oldSched = db.schedules.find((s) => s.id === appt.schedule_id)
    if (oldSched) {
      oldSched.remaining_quota = Math.min(oldSched.max_quota, oldSched.remaining_quota + 1)
      oldSched.booked_count = Math.max(0, oldSched.booked_count - 1)
    }
    targetSched.remaining_quota -= 1
    targetSched.booked_count += 1
    appt.schedule_id = targetSched.id
    appt.schedule_date = targetSched.schedule_date
    appt.time_slot = `${targetSched.start_time}-${targetSched.end_time}`
    appt.counselor_name = targetSched.counselor_name
    appt.consult_mode_label = targetSched.consult_mode_label
    appt.location = targetSched.location
    saveDb(db)
    return Promise.resolve(okResponse(config, appt))
  }

  const cancelMatch = matchPath(path, '/appointments/:id/cancel')
  if (method === 'post' && cancelMatch) {
    const appt = db.appointments.find((a) => String(a.id) === cancelMatch[0])
    if (appt && appt.status <= 1) {
      appt.status = 3
      appt.status_label = APPT_STATUS_LABELS[3]
      const oldSched = db.schedules.find((s) => s.id === appt.schedule_id)
      if (oldSched) {
        oldSched.remaining_quota = Math.min(oldSched.max_quota, oldSched.remaining_quota + 1)
        oldSched.booked_count = Math.max(0, oldSched.booked_count - 1)
      }
      saveDb(db)
    }
    return Promise.resolve(okResponse(config, { ok: true }))
  }

  // 兜底：未在离线模式开放的接口返回友好空响应
  return Promise.resolve(okResponse(config, { items: [], total: 0 }))
}

/** 快捷生成本地示例 CSV 模板（离线模式下载用） */
export function buildStudyLogCsvTemplate() {
  return [
    '日期,有效学习时长,睡眠时长,就寝时间,起床时间,模考科目,模考得分',
    `${offsetDate(0)},8.0,7.5,23:15,06:45,英语一,66`,
    `${offsetDate(-1)},7.5,7.0,23:30,06:30,,`,
  ].join('\n')
}
