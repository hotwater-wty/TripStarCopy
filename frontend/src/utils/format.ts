// 日期、金额等格式化工具
export const localeTagOf = (locale: string): string => {
  const value = String(locale || 'zh').toLowerCase()
  if (value.startsWith('zh')) return 'zh-CN'
  if (value.startsWith('ja')) return 'ja-JP'
  if (value.startsWith('en')) return 'en-US'
  return 'zh-CN'
}

export const roundAmount = (value: number): number =>
  Math.round((value + Number.EPSILON) * 100) / 100

export const toAmountNumber = (value: unknown): number => {
  const numeric = Number(value)
  if (!Number.isFinite(numeric) || numeric <= 0) return 0
  return numeric
}

export const formatAmount = (value: number): string => {
  const rounded = roundAmount(value)
  return Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(2)
}

const parseDateParts = (raw: string): { year: number; month: number; day: number } | null => {
  const text = String(raw || '').trim()
  const matched = text.match(/^(\d{4})\D+(\d{1,2})\D+(\d{1,2})/)
  if (!matched) return null
  const year = Number(matched[1])
  const month = Number(matched[2])
  const day = Number(matched[3])
  if (!year || !month || !day) return null
  return { year, month, day }
}

const toDate = (raw: string): Date | null => {
  const parts = parseDateParts(raw)
  if (!parts) return null
  return new Date(parts.year, parts.month - 1, parts.day)
}

/** 2026-12-22 → 12/22 */
export const formatShortDate = (raw: string): string => {
  const parts = parseDateParts(raw)
  if (!parts) return raw || '—'
  return `${String(parts.month).padStart(2, '0')}/${String(parts.day).padStart(2, '0')}`
}

/** 2026-12-22 → 2026 年 12 月 22 日（随 locale） */
export const formatLongDate = (raw: string, localeTag: string): string => {
  const date = toDate(raw)
  if (!date) return raw || '—'
  try {
    return new Intl.DateTimeFormat(localeTag, { year: 'numeric', month: 'long', day: 'numeric' }).format(date)
  } catch {
    return raw
  }
}

/** 2026-12-22 → 周二 / Tue */
export const formatWeekday = (raw: string, localeTag: string, style: 'long' | 'short' = 'short'): string => {
  const date = toDate(raw)
  if (!date) return ''
  try {
    return new Intl.DateTimeFormat(localeTag, { weekday: style }).format(date)
  } catch {
    return ''
  }
}

export const formatHistoryTime = (raw: string, localeTag: string): string => {
  const date = new Date(raw)
  if (Number.isNaN(date.getTime())) return raw || ''
  try {
    return new Intl.DateTimeFormat(localeTag, {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    }).format(date)
  } catch {
    return raw
  }
}

export const addDays = (ymd: string, days: number): string | null => {
  const date = toDate(ymd)
  if (!date) return null
  date.setDate(date.getDate() + days)
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

export type WeatherKind = 'sunny' | 'partly-cloudy' | 'cloudy' | 'overcast' | 'rain' | 'snow' | 'unknown'

export const detectWeatherKind = (text: string): WeatherKind => {
  const value = String(text || '').toLowerCase()
  if (!value) return 'unknown'
  if (/(雪|snow|sleet)/i.test(value)) return 'snow'
  if (/(雨|rain|shower|drizzle|storm|雷)/i.test(value)) return 'rain'
  if (/(多云|partly|cloud)/i.test(value) && !/(阴|overcast)/i.test(value)) return 'partly-cloudy'
  if (/(阴|overcast|fog|雾|霾)/i.test(value)) return 'overcast'
  if (/(晴|sun|clear)/i.test(value)) return 'sunny'
  if (/(cloud|云)/i.test(value)) return 'cloudy'
  return 'unknown'
}
