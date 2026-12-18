// 行程攻略导出（PNG）：在离屏容器中排版一张长图，再用 html2canvas 截取
import html2canvas from 'html2canvas'
import { i18n } from '@/i18n'
import { getCurrentLocale } from '@/i18n'
import {
  formatAmount,
  formatLongDate,
  formatShortDate,
  formatWeekday,
  localeTagOf,
  roundAmount,
  toAmountNumber,
} from '@/utils/format'
import type { TripPlan } from '@/types'

const escapeHtml = (value: unknown): string =>
  String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')

const COLORS = {
  bg: '#0d141c',
  surface: '#121c26',
  line: 'rgba(233, 226, 208, 0.14)',
  text: '#f2ecde',
  text2: '#b6b3a4',
  text3: '#79838d',
  amber: '#ff8a3d',
  amber2: '#ffb25e',
  jade: '#5cc8ae',
  sky: '#7bc0e8',
  hotel: '#ffc46b',
  display: "'Fraunces', 'Noto Serif SC', 'Songti SC', 'STSong', serif",
  body: "'Outfit', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif",
}

const buildSheet = (plan: TripPlan, tag: string, t: (key: string, params?: Record<string, unknown>) => string): string => {
  const days = plan.days || []
  const weatherList = plan.weather_info || []
  const cities = (plan.cities || []).filter(Boolean)
  const cityTitle = cities.length > 1 ? cities.join(' → ') : plan.city || cities[0] || ''
  const totalAttractions = days.reduce((sum, day) => sum + (day.attractions?.length || 0), 0)

  let attractionTotal = 0
  let hotelTotal = 0
  let mealTotal = 0
  days.forEach((day) => {
    ;(day.attractions || []).forEach((a) => { attractionTotal += toAmountNumber(a.ticket_price) })
    if (day.hotel) hotelTotal += toAmountNumber(day.hotel.estimated_cost)
    ;(day.meals || []).forEach((m) => { mealTotal += toAmountNumber(m.estimated_cost) })
  })
  attractionTotal = roundAmount(attractionTotal)
  hotelTotal = roundAmount(hotelTotal)
  mealTotal = roundAmount(mealTotal)
  const transportTotal = roundAmount(toAmountNumber(plan.budget?.total_transportation))
  const total = roundAmount(attractionTotal + hotelTotal + mealTotal + transportTotal)

  const mealLabel = (type: string): string => {
    const raw = String(type || '').trim()
    if (!raw) return ''
    const key = `result.days.meals.${raw.toLowerCase()}`
    return i18n.global.te(key) ? t(key) : raw
  }

  const daysHtml = days
    .map((day, index) => {
      const weather = weatherList[index]
      const stops = (day.attractions || [])
        .map((stop, stopIndex) => {
          const price = toAmountNumber(stop.ticket_price) > 0
            ? t('export.ticket', { price: formatAmount(stop.ticket_price) })
            : t('result.days.free')
          const reserve = stop.reservation_required
            ? `<span style="display:inline-block;margin-left:8px;padding:1px 7px;border:1px solid rgba(255,138,61,0.4);border-radius:999px;color:${COLORS.amber2};font-size:11px;">${escapeHtml(t('result.days.reserveTitle'))}</span>`
            : ''
          const tips = stop.reservation_required && stop.reservation_tips
            ? `<div style="margin-top:3px;font-size:12px;color:${COLORS.amber2};line-height:1.55;">${escapeHtml(stop.reservation_tips)}</div>`
            : ''
          return `
            <div style="padding:9px 0;border-top:1px dashed ${COLORS.line};">
              <div style="display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;">
                <span style="font-family:${COLORS.body};font-size:12px;color:${COLORS.amber2};font-weight:600;">${stopIndex + 1}</span>
                <span style="font-size:14px;font-weight:600;">${escapeHtml(stop.name)}</span>
                <span style="font-size:12px;color:${COLORS.text3};">${escapeHtml(t('export.duration', { min: stop.visit_duration || 0 }))} · ${price}</span>
                ${reserve}
              </div>
              ${stop.address ? `<div style="margin-top:3px;font-size:12px;color:${COLORS.text3};">${escapeHtml(stop.address)}</div>` : ''}
              ${tips}
            </div>`
        })
        .join('')

      const meals = (day.meals || [])
        .map((meal) => {
          const cost = toAmountNumber(meal.estimated_cost)
          return `<span style="display:inline-block;margin:0 12px 4px 0;font-size:12.5px;color:${COLORS.text2};">${escapeHtml(mealLabel(meal.type))} · ${escapeHtml(meal.name)}${cost > 0 ? ` (¥${formatAmount(cost)})` : ''}</span>`
        })
        .join('')

      const hotel = day.hotel
        ? `<div style="margin-top:10px;padding:9px 12px;border:1px solid ${COLORS.line};border-radius:10px;background:rgba(255,255,255,0.02);font-size:12.5px;color:${COLORS.text2};">
            <span style="color:${COLORS.text3};">${escapeHtml(t('result.days.hotelTitle'))}：</span>
            <span style="color:${COLORS.text};font-weight:600;">${escapeHtml(day.hotel.name)}</span>
            <span> · ¥${formatAmount(day.hotel.estimated_cost)}${escapeHtml(t('result.days.perNight'))}${day.hotel.type ? ` · ${escapeHtml(day.hotel.type)}` : ''}</span>
          </div>`
        : ''

      const transfer = day.transfer_info
        ? `<div style="margin-top:8px;padding:7px 12px;border:1px solid rgba(92,200,174,0.35);border-radius:9px;background:rgba(92,200,174,0.08);font-size:12.5px;color:${COLORS.jade};">${escapeHtml(t('result.days.transferInfo'))} · ${escapeHtml(day.transfer_info)}</div>`
        : ''

      const weatherLine = weather
        ? `<span style="font-size:12px;color:${COLORS.sky};">${escapeHtml(weather.day_weather || '')} ${Number(weather.day_temp) || 0}℃ / ${escapeHtml(weather.night_weather || '')} ${Number(weather.night_temp) || 0}℃</span>`
        : ''

      return `
        <div style="margin-bottom:14px;padding:16px 20px 14px;border:1px solid ${COLORS.line};border-radius:14px;background:${COLORS.surface};">
          <div style="display:flex;align-items:baseline;gap:10px;flex-wrap:wrap;margin-bottom:6px;">
            <span style="font-family:${COLORS.display};font-size:19px;font-weight:600;">${escapeHtml(t('export.dayTitle', { day: index + 1 }))} · ${escapeHtml(day.city || plan.city || '')}</span>
            <span style="font-size:12px;color:${COLORS.text3};">${escapeHtml(formatLongDate(day.date, tag))} · ${escapeHtml(formatWeekday(day.date, tag, 'short'))}</span>
            ${weatherLine}
          </div>
          ${transfer}
          ${day.description ? `<p style="margin:0 0 6px;font-size:13px;line-height:1.7;color:${COLORS.text2};">${escapeHtml(day.description)}</p>` : ''}
          ${stops ? `<div style="margin-top:8px;">${stops}</div>` : ''}
          ${meals ? `<div style="margin-top:10px;padding-top:9px;border-top:1px dashed ${COLORS.line};">${meals}</div>` : ''}
          ${hotel}
        </div>`
    })
    .join('')

  const budgetCells = [
    { label: t('result.budget.attraction'), value: attractionTotal, color: COLORS.amber },
    { label: t('result.budget.hotel'), value: hotelTotal, color: COLORS.hotel },
    { label: t('result.budget.meal'), value: mealTotal, color: COLORS.jade },
    { label: t('result.budget.transport'), value: transportTotal, color: COLORS.sky },
  ]
    .map((cell) => `
      <div style="flex:1;min-width:0;padding:10px 12px;border:1px solid ${COLORS.line};border-radius:11px;background:rgba(255,255,255,0.02);">
        <div style="font-size:11.5px;color:${COLORS.text3};display:flex;align-items:center;gap:6px;"><i style="display:inline-block;width:8px;height:8px;border-radius:2px;background:${cell.color};"></i>${escapeHtml(cell.label)}</div>
        <div style="margin-top:3px;font-family:${COLORS.display};font-size:19px;font-weight:600;">¥${formatAmount(cell.value)}</div>
      </div>`)
    .join('')

  const weatherRows = weatherList
    .map((w, index) => `
      <div style="display:flex;gap:14px;align-items:baseline;padding:7px 0;border-top:1px dashed ${COLORS.line};font-size:12.5px;color:${COLORS.text2};">
        <span style="width:150px;color:${COLORS.text};font-weight:600;">${escapeHtml(t('export.dayTitle', { day: index + 1 }))} · ${escapeHtml(formatLongDate(w.date, tag))}</span>
        <span style="flex:1;">${escapeHtml(w.day_weather || '—')} ${Number(w.day_temp) || 0}℃ / ${escapeHtml(w.night_weather || '—')} ${Number(w.night_temp) || 0}℃</span>
        <span style="color:${COLORS.text3};">${escapeHtml(w.wind_direction || '')} ${escapeHtml(w.wind_power || '')}</span>
      </div>`)
    .join('')

  const suggestions = String(plan.overall_suggestions || '').trim()

  return `
    <div style="width:960px;box-sizing:border-box;padding:44px 48px 34px;background:${COLORS.bg};color:${COLORS.text};font-family:${COLORS.body};">
      <div style="display:flex;align-items:center;gap:9px;color:${COLORS.amber};font-size:13px;font-weight:600;letter-spacing:0.04em;">
        <span style="display:inline-block;width:8px;height:8px;background:${COLORS.amber};transform:rotate(45deg);"></span>
        TripStar · 旅途星辰
      </div>
      <h1 style="margin:14px 0 6px;font-family:${COLORS.display};font-size:44px;font-weight:600;line-height:1.15;">${escapeHtml(t('export.title', { city: cityTitle }))}</h1>
      <p style="margin:0;font-size:14px;color:${COLORS.text2};">${escapeHtml(t('export.subtitle', { start: formatShortDate(plan.start_date), end: formatShortDate(plan.end_date), days: days.length }))} · ${totalAttractions} ${escapeHtml(t('result.overview.stats.attractionsUnit'))}${escapeHtml(t('result.overview.stats.attractions'))}</p>
      <div style="height:2px;width:120px;background:linear-gradient(90deg, ${COLORS.amber}, transparent);margin:18px 0 24px;border-radius:2px;"></div>

      ${suggestions ? `<div style="margin-bottom:22px;padding:16px 20px;border:1px solid ${COLORS.line};border-radius:14px;background:${COLORS.surface};">
        <div style="font-family:${COLORS.display};font-size:17px;font-weight:600;margin-bottom:6px;color:${COLORS.amber2};">${escapeHtml(t('export.suggestionsTitle'))}</div>
        <p style="margin:0;font-size:13px;line-height:1.75;color:${COLORS.text2};white-space:pre-line;">${escapeHtml(suggestions)}</p>
      </div>` : ''}

      ${daysHtml}

      <div style="margin-top:20px;padding:16px 20px;border:1px solid ${COLORS.line};border-radius:14px;background:${COLORS.surface};">
        <div style="font-family:${COLORS.display};font-size:18px;font-weight:600;margin-bottom:10px;">${escapeHtml(t('export.budgetTitle'))}</div>
        <div style="display:flex;align-items:center;gap:14px;flex-wrap:wrap;">
          <div style="padding-right:18px;border-right:1px dashed ${COLORS.line};">
            <div style="font-size:11.5px;color:${COLORS.text3};">${escapeHtml(t('result.budget.total'))}</div>
            <div style="font-family:${COLORS.display};font-size:32px;font-weight:600;color:${COLORS.amber};">¥${formatAmount(total)}</div>
          </div>
          <div style="flex:1;display:flex;gap:8px;flex-wrap:wrap;">${budgetCells}</div>
        </div>
      </div>

      ${weatherRows ? `<div style="margin-top:20px;padding:16px 20px;border:1px solid ${COLORS.line};border-radius:14px;background:${COLORS.surface};">
        <div style="font-family:${COLORS.display};font-size:18px;font-weight:600;margin-bottom:8px;">${escapeHtml(t('export.weatherTitle'))}</div>
        ${weatherRows}
      </div>` : ''}

      <div style="margin-top:22px;text-align:center;font-size:11.5px;color:${COLORS.text3};letter-spacing:0.03em;">${escapeHtml(t('export.footer'))}</div>
    </div>`
}

export async function exportPlanAsImage(plan: TripPlan, planId?: string): Promise<void> {
  const t = i18n.global.t
  const tag = localeTagOf(String(getCurrentLocale()))
  const host = document.createElement('div')
  host.style.cssText = 'position:fixed;left:-99999px;top:0;z-index:-1;pointer-events:none;'
  host.innerHTML = buildSheet(plan, tag, t)
  document.body.appendChild(host)

  try {
    const sheet = host.firstElementChild as HTMLElement | null
    if (!sheet) throw new Error('export sheet missing')
    if (document.fonts?.ready) {
      await Promise.race([document.fonts.ready, new Promise((resolve) => setTimeout(resolve, 1500))])
    }
    const canvas = await html2canvas(sheet, {
      scale: 2,
      backgroundColor: COLORS.bg,
      logging: false,
      useCORS: true,
      windowWidth: Math.max(sheet.scrollWidth, 960),
      windowHeight: Math.max(sheet.scrollHeight, 100),
    })
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/png'))
    if (!blob) throw new Error('canvas toBlob failed')
    const url = URL.createObjectURL(blob)
    const city = (plan.city || 'TripStar').replace(/[\\/:*?"<>|\s]+/g, '')
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = `${t('export.filePrefix')}_${city}_${plan.start_date || ''}${planId ? `_${planId.slice(0, 8)}` : ''}.png`
    document.body.appendChild(anchor)
    anchor.click()
    anchor.remove()
    setTimeout(() => URL.revokeObjectURL(url), 4000)
  } finally {
    host.remove()
  }
}
