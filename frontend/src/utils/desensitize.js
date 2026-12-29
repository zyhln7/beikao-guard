/**
 * 前端数据脱敏工具函数与统一业务枚举中文映射。
 * 注意：核心安全脱敏由后端 Pydantic/DataDesensitizer 强制执行，本文件仅作辅助兜底与文案统一。
 */

const COMPOUND_SURNAMES = [
  '欧阳', '太史', '端木', '上官', '司马', '东方', '独孤', '南宫',
  '诸葛', '皇甫', '慕容', '长孙', '宇文', '司徒', '司空', '令狐',
]

export const EXAM_TYPE_MAP = {
  civil_service: '考公',
  postgraduate: '考研',
}

export const PREP_STAGE_MAP = {
  early: '早期准备',
  mid: '中期复习',
  sprint: '考前冲刺',
}

export const WARNING_LEVEL_MAP = {
  0: { label: '正常（绿）', shortLabel: '正常', className: 'risk-0', color: '#5d8a7b' },
  1: { label: '轻度关注（黄）', shortLabel: '轻度关注', className: 'risk-1', color: '#d9a441' },
  2: { label: '中度预警（橙）', shortLabel: '中度预警', className: 'risk-2', color: '#e66e2e' },
  3: { label: '高危危机（红）', shortLabel: '高危危机', className: 'risk-3', color: '#c0392b' },
}

export const PRIVACY_OPTIONS = [
  { value: 0, label: '私密', desc: '仅本人可见，后台仅抽取脱敏聚合统计特征' },
  { value: 1, label: '预警触发可见', desc: '平时完全私密，仅在橙/红预警时向责任咨询师开放' },
  { value: 2, label: '完全授权', desc: '授权责任咨询师查阅历史记录，便于面对面精准支持' },
]

export const ROLE_HOME_PATH = {
  student: '/student/checkins',
  counselor: '/counselor',
  admin: '/admin',
}

/** 手机号脱敏：保留前3后4 */
export function maskPhone(phone) {
  if (!phone) return ''
  const str = String(phone).trim()
  if (str.length >= 7) return `${str.slice(0, 3)}****${str.slice(-4)}`
  return '***'
}

/** 姓名脱敏：保留姓氏 */
export function maskName(name) {
  if (!name) return ''
  const str = String(name).trim()
  if (str.length <= 1) return str
  const compound = COMPOUND_SURNAMES.find((item) => str.startsWith(item) && str.length > item.length)
  return compound ? `${compound}*` : `${str[0]}*`
}
