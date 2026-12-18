<template>
  <section class="result-section" aria-labelledby="overview-title">
    <div class="page-head">
      <div>
        <h1 id="overview-title" class="page-title">{{ title }}</h1>
        <p class="page-sub">
          {{ formatLongDate(plan.start_date, tag) }} — {{ formatLongDate(plan.end_date, tag) }}
          · {{ t('common.dayCount', { count: days.length }) }}
          · {{ totalAttractions }} {{ t('result.overview.stats.attractionsUnit') }}{{ t('result.overview.stats.attractions') }}
        </p>
      </div>
    </div>

    <!-- 指标条 -->
    <div class="stats">
      <div class="stat">
        <div class="stat-label">{{ t('result.overview.stats.days') }}</div>
        <div class="stat-value">
          {{ days.length }}<span class="unit">{{ t('home.slip.dayUnit') }}</span>
        </div>
        <div class="stat-note">
          {{ t('result.overview.stats.daysNote', { start: weekdayOf(plan.start_date), end: weekdayOf(plan.end_date) }) }}
        </div>
      </div>
      <div class="stat">
        <div class="stat-label">{{ t('result.overview.stats.attractions') }}</div>
        <div class="stat-value">
          {{ totalAttractions }}<span class="unit">{{ t('result.overview.stats.attractionsUnit') }}</span>
        </div>
        <div class="stat-note">
          {{ reserveCount > 0
            ? t('result.overview.stats.reserveNote', { min: perDayMin, max: perDayMax, n: reserveCount })
            : t('result.overview.stats.reserveNoteNone', { min: perDayMin, max: perDayMax }) }}
        </div>
      </div>
      <div class="stat">
        <div class="stat-label">{{ t('result.overview.stats.budget') }}</div>
        <div class="stat-value">¥{{ formatAmount(derived.total) }}</div>
        <div class="stat-bar" aria-hidden="true">
          <i v-for="seg in budgetSegments" :key="seg.key" :style="{ width: seg.width, background: seg.color }"></i>
        </div>
        <div class="stat-note">
          {{ t('result.overview.stats.budgetNote', {
            a: formatAmount(derived.attraction),
            b: formatAmount(derived.hotel),
            c: formatAmount(derived.meal),
            d: formatAmount(derived.transport),
          }) }}
        </div>
      </div>
      <div class="stat">
        <div class="stat-label">{{ t('result.overview.stats.weather') }}</div>
        <div class="stat-value">
          <template v-if="weather.length">
            {{ maxHigh }}℃<span class="tilde">~</span>{{ minLow }}℃
          </template>
          <template v-else>—</template>
        </div>
        <div class="stat-note">{{ weatherSummary }}</div>
      </div>
    </div>

    <!-- 路线一览 -->
    <div class="sec-head">
      <h2 class="sec-title">{{ t('result.overview.routeTitle') }}</h2>
      <span class="sec-meta">{{ t('result.overview.routeMeta') }}</span>
      <div class="sec-spacer"></div>
      <div class="route-nav-group">
        <div class="day-pills" role="tablist" :aria-label="t('result.overview.daySwitch')">
          <button
            v-for="(day, index) in days"
            :key="index"
            class="day-pill"
            :class="{ 'is-active': index === activeDay }"
            type="button"
            role="tab"
            :aria-selected="index === activeDay"
            @click="selectDay(index)"
          >
            <span class="dot" :style="{ background: dayDotColor(index) }"></span>
            {{ t('result.overview.dayTab', { day: index + 1 }) }}
            <span class="muted">{{ pillMuted(day, index) }}</span>
          </button>
        </div>
        <div class="track-nav">
          <button class="icon-btn icon-btn-xs" type="button" :aria-label="t('result.overview.prev')" @click="scrollTrack(-1)">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 6l-6 6 6 6" /></svg>
          </button>
          <span class="track-counter">{{ trackCounter }} / {{ activeStops.length }}</span>
          <button class="icon-btn icon-btn-xs" type="button" :aria-label="t('result.overview.next')" @click="scrollTrack(1)">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 6l6 6-6 6" /></svg>
          </button>
        </div>
      </div>
    </div>
    <div class="track-wrap">
      <div v-if="activeStops.length === 0" class="history-state">{{ t('result.days.attractionsTitle') }} · —</div>
      <div v-else ref="trackRef" class="track" @scroll="updateCounter">
        <a
          v-for="(stop, index) in activeStops"
          :key="`${activeDay}-${index}-${stop.name}`"
          class="stop-card"
          :href="daysHref"
          :aria-label="t('result.overview.goDayAria', { index: index + 1, name: stop.name, day: activeDay + 1 })"
          @click.prevent="goDay"
        >
          <PhotoPlate :name="stop.name" :city="stopCity" />
          <div class="stop-body">
            <span class="stop-index">{{ t('result.overview.stopIndex', { index: index + 1 }) }}</span>
            <span class="stop-name">{{ stop.name }}</span>
            <span class="stop-addr">{{ stop.address }}</span>
            <span class="stop-meta">
              <span>{{ t('result.days.stayLabel', { min: stop.visit_duration || 0 }) }}</span>
              <span class="stop-price" :class="{ 'is-free': toAmountNumber(stop.ticket_price) <= 0 }">
                {{ toAmountNumber(stop.ticket_price) > 0 ? `¥${formatAmount(stop.ticket_price)}` : t('common.priceFree') }}
              </span>
              <span v-if="stop.reservation_required" class="chip chip-amber">{{ t('result.overview.needReserve') }}</span>
            </span>
          </div>
        </a>
      </div>
    </div>

    <!-- 行前建议 -->
    <template v-if="adviceItems.length || adviceRaw">
      <div class="sec-head">
        <h2 class="sec-title">{{ t('result.overview.adviceTitle') }}</h2>
        <span v-if="adviceItems.length" class="sec-meta">{{ t('result.overview.adviceCount', { count: adviceItems.length }) }}</span>
      </div>
      <div class="advice" :class="{ 'is-expanded': expanded }">
        <div v-if="adviceItems.length" class="advice-list">
          <div
            v-for="(item, index) in adviceItems"
            :key="index"
            class="advice-item"
            :class="{ 'is-hidden': index >= PREVIEW_COUNT }"
          >
            <span class="num">{{ item.num }}</span>
            <span><b v-if="item.title">{{ item.title }}</b>{{ item.text }}</span>
          </div>
        </div>
        <p v-else class="advice-raw">{{ adviceRaw }}</p>
        <div v-if="adviceItems.length > PREVIEW_COUNT" class="advice-more">
          <button class="advice-toggle" type="button" :aria-expanded="expanded" @click="expanded = !expanded">
            <span>{{ expanded ? t('result.overview.collapse') : t('result.overview.expandAll', { count: adviceItems.length }) }}</span>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6" /></svg>
          </button>
        </div>
      </div>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import PhotoPlate from '@/components/PhotoPlate.vue'
import { formatAmount, formatLongDate, formatShortDate, formatWeekday, localeTagOf, roundAmount, toAmountNumber } from '@/utils/format'
import type { Attraction, DayPlan, TripPlan, WeatherInfo } from '@/types'

const props = defineProps<{
  plan: TripPlan
  activeDay: number
}>()
const emit = defineEmits<{
  'update:activeDay': [value: number]
  goDay: [dayIndex: number]
}>()

const { t, locale } = useI18n()
const tag = computed(() => localeTagOf(String(locale.value)))

const PREVIEW_COUNT = 3
const daysHref = '#sec-days'

const days = computed<DayPlan[]>(() => props.plan.days || [])
const weather = computed<WeatherInfo[]>(() => props.plan.weather_info || [])

const title = computed(() => {
  const cities = (props.plan.cities || []).map((c) => String(c || '').trim()).filter(Boolean)
  if (cities.length > 1) return cities.join(' → ')
  return props.plan.city || cities[0] || ''
})

const totalAttractions = computed(() =>
  days.value.reduce((sum, day) => sum + (day.attractions?.length || 0), 0)
)
const reserveCount = computed(() =>
  days.value.reduce(
    (sum, day) => sum + (day.attractions || []).filter((a) => a.reservation_required).length,
    0
  )
)
const perDayCounts = computed(() => days.value.map((day) => day.attractions?.length || 0))
const perDayMin = computed(() => (perDayCounts.value.length ? Math.min(...perDayCounts.value) : 0))
const perDayMax = computed(() => (perDayCounts.value.length ? Math.max(...perDayCounts.value) : 0))

const derived = computed(() => {
  let attraction = 0
  let hotel = 0
  let meal = 0
  days.value.forEach((day) => {
    ;(day.attractions || []).forEach((a) => { attraction += toAmountNumber(a.ticket_price) })
    if (day.hotel) hotel += toAmountNumber(day.hotel.estimated_cost)
    ;(day.meals || []).forEach((m) => { meal += toAmountNumber(m.estimated_cost) })
  })
  const transport = toAmountNumber(props.plan.budget?.total_transportation)
  attraction = roundAmount(attraction)
  hotel = roundAmount(hotel)
  meal = roundAmount(meal)
  const total = roundAmount(attraction + hotel + meal + transport)
  return { attraction, hotel, meal, transport: roundAmount(transport), total }
})

const BUDGET_COLORS = [
  { key: 'attraction', color: '#ff8a3d', amount: () => derived.value.attraction },
  { key: 'hotel', color: '#ffc46b', amount: () => derived.value.hotel },
  { key: 'meal', color: '#5cc8ae', amount: () => derived.value.meal },
  { key: 'transport', color: '#7bc0e8', amount: () => derived.value.transport },
]

const budgetSegments = computed(() =>
  BUDGET_COLORS.map(({ key, color, amount }) => {
    const value = amount()
    const pct = derived.value.total > 0 ? (value / derived.value.total) * 100 : 0
    return { key, color, width: `${pct.toFixed(1)}%`, value }
  }).filter((seg) => seg.value > 0)
)

const maxHigh = computed(() => (weather.value.length ? Math.max(...weather.value.map((w) => Number(w.day_temp) || 0)) : 0))
const minLow = computed(() => (weather.value.length ? Math.min(...weather.value.map((w) => Number(w.night_temp) || 0)) : 0))

const weatherSummary = computed(() =>
  weather.value
    .map((w, index) => {
      const datePart = String(w.date || '').slice(8, 10)
      const dayNum = datePart ? Number(datePart) : index + 1
      return `${dayNum}日${w.day_weather || ''}`
    })
    .join(' · ')
)

const weekdayOf = (raw: string): string => formatWeekday(raw, tag.value, 'short') || '—'

const dayDotColor = (index: number): string => (index % 2 === 0 ? '#ff8a3d' : '#5cc8ae')

const pillMuted = (day: DayPlan, index: number): string => {
  const w = weather.value[index]
  const parts = [formatShortDate(day.date), formatWeekday(day.date, tag.value, 'short')].filter(Boolean)
  if (w) parts.push(`${w.day_weather || ''} ${Number(w.day_temp) || 0}℃`.trim())
  return parts.join(' ')
}

const activeStops = computed<Attraction[]>(() => days.value[props.activeDay]?.attractions || [])
const stopCity = computed(() => days.value[props.activeDay]?.city || props.plan.city)

const trackRef = ref<HTMLElement | null>(null)
const trackCounter = ref(1)

const updateCounter = () => {
  const track = trackRef.value
  if (!track) return
  const card = track.querySelector<HTMLElement>('.stop-card')
  const total = activeStops.value.length
  if (!card || total === 0) {
    trackCounter.value = 1
    return
  }
  const step = card.getBoundingClientRect().width + 14
  const current = Math.min(total, Math.max(1, Math.round(track.scrollLeft / step) + 1))
  trackCounter.value = current
}

const scrollTrack = (direction: number) => {
  trackRef.value?.scrollBy({ left: direction * 242, behavior: 'smooth' })
}

const selectDay = (index: number) => {
  emit('update:activeDay', index)
}

watch(() => props.activeDay, async () => {
  trackCounter.value = 1
  await nextTick()
  if (trackRef.value) trackRef.value.scrollLeft = 0
})

const goDay = () => emit('goDay', props.activeDay)

// ============ 行前建议解析 ============
interface AdviceItem { num: string; title: string; text: string }

const adviceRaw = computed(() => String(props.plan.overall_suggestions || '').trim())

const parseAdvice = (raw: string): AdviceItem[] => {
  const text = raw.replace(/\r/g, '').trim()
  if (!text) return []

  const marker = /(?:^|\n|\s)(\d{1,2})[.、)）]\s*(?!\d)/g
  const matches: Array<{ index: number; end: number; num: string }> = []
  let m: RegExpExecArray | null
  while ((m = marker.exec(text)) !== null) {
    matches.push({ index: m.index, end: m.index + m[0].length, num: m[1] })
  }

  let pieces: Array<{ num: string; body: string }> = []
  if (matches.length && text.slice(0, matches[0].index).trim().length <= 2) {
    pieces = matches.map((match, i) => {
      const stop = i + 1 < matches.length ? matches[i + 1].index : text.length
      return { num: match.num, body: text.slice(match.end, stop).trim() }
    })
  } else {
    const lines = text.split('\n').map((line) => line.trim()).filter(Boolean)
    if (lines.length > 1) {
      pieces = lines.map((line, i) => {
        const stripped = line.replace(/^(\d{1,2})[.、)）]\s*/, '')
        return { num: String(i + 1), body: stripped }
      })
    } else {
      pieces = [{ num: '1', body: text }]
    }
  }

  return pieces.filter((p) => p.body).map((p) => {
    const titled = p.body.match(/^([^：:。，,]{1,16})[：:]\s*([\s\S]+)$/)
    if (titled) return { num: p.num, title: `${titled[1]}：`, text: titled[2].trim() }
    return { num: p.num, title: '', text: p.body }
  })
}

const adviceItems = computed<AdviceItem[]>(() => {
  const raw = adviceRaw.value
  if (!raw) return []
  const parsed = parseAdvice(raw)
  return parsed.length > 1 ? parsed : []
})
const expanded = ref(false)
</script>

<style scoped>
.stop-card {
  flex: 0 0 228px;
  scroll-snap-align: start;
}
</style>
