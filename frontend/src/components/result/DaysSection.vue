<template>
  <section class="result-section" aria-labelledby="days-title">
    <div class="page-head">
      <div>
        <h1 id="days-title" class="page-title">{{ t('result.days.title') }}</h1>
        <p class="page-sub">{{ t('result.days.meta', { days: days.length, attractions: totalAttractions, meals: totalMeals }) }}</p>
      </div>
    </div>

    <div class="day-tabs" role="tablist" :aria-label="t('result.overview.daySwitch')">
      <button
        v-for="(d, index) in days"
        :key="index"
        class="day-tab"
        :class="{ 'is-active': index === activeIndex }"
        type="button"
        role="tab"
        :aria-selected="index === activeIndex"
        @click="select(index)"
      >
        <span class="t1">
          {{ t('result.overview.dayTab', { day: index + 1 }) }}
          <span v-if="d.is_transfer_day" class="chip chip-amber">{{ t('result.days.transferBadge') }}</span>
          <span v-if="weatherAt(index)" class="chip chip-sky">{{ weatherAt(index)?.day_weather }} {{ weatherAt(index)?.day_temp }}℃</span>
        </span>
        <span class="t2">{{ tabSub(d) }}</span>
      </button>
    </div>

    <template v-if="day">
      <section class="day-intro">
        <div class="day-intro-head">
          <h2 class="day-title">{{ t('common.dayNumber', { day: activeIndex + 1 }) }} · {{ day.city || plan.city }}</h2>
          <span class="day-date">{{ day.date }}{{ weekdayLong ? ` · ${weekdayLong}` : '' }}</span>
          <span v-if="currentWeather" class="chip chip-sky chip-dot">
            {{ t('result.days.weatherChip', {
              dayWeather: currentWeather.day_weather,
              dayTemp: currentWeather.day_temp,
              nightTemp: currentWeather.night_temp,
            }) }}
          </span>
        </div>
        <p v-if="day.description" class="day-desc">{{ day.description }}</p>
        <dl class="day-meta">
          <div>
            <dt>{{ t('result.days.transport') }}</dt>
            <dd :class="{ 'is-empty': !day.transportation }">{{ day.transportation || '—' }}</dd>
          </div>
          <div>
            <dt>{{ t('result.days.accommodation') }}</dt>
            <dd :class="{ 'is-empty': !day.accommodation }">{{ day.accommodation || '—' }}</dd>
          </div>
        </dl>
      </section>

      <div v-if="day.is_transfer_day || day.transfer_info" class="transfer-banner" style="margin-top: 12px">
        <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="flex: none; margin-top: 2px"><path d="M4 15V7a3 3 0 0 1 3-3h10a3 3 0 0 1 3 3v8M4 15h16M4 15l-1.5 3h19L20 15M8 15v3M16 15v3" /><circle cx="8" cy="11" r="1" /><circle cx="16" cy="11" r="1" /></svg>
        <span>
          <strong>{{ t('result.days.transferInfo') }}</strong>
          <template v-if="day.transfer_info"> · {{ day.transfer_info }}</template>
          <template v-else> · {{ t('result.days.transferBadge') }}</template>
        </span>
      </div>

      <!-- 景点时间线 -->
      <div class="block-head">
        {{ t('result.days.attractionsTitle') }}
        <span class="count">{{ t('result.days.stationsCount', { n: day.attractions.length }) }}</span>
      </div>
      <div v-if="day.attractions.length" class="timeline">
        <article v-for="(stop, index) in day.attractions" :key="`${index}-${stop.name}`" class="stop">
          <div class="stop-card-lg">
            <PhotoPlate :name="stop.name" :city="day.city || plan.city" />
            <div class="body">
              <div class="name-row">
                <span class="order">{{ t('result.overview.stopIndex', { index: index + 1 }) }}</span>
                <h3 class="name">{{ stop.name }}</h3>
                <span v-if="stop.category" class="chip">{{ stop.category }}</span>
                <span v-if="editMode" class="row-actions">
                  <button
                    class="icon-btn icon-btn-xs"
                    type="button"
                    :disabled="index === 0"
                    :aria-label="t('result.days.moveUp')"
                    :title="t('result.days.moveUp')"
                    @click="moveStop(index, -1)"
                  >
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 19V5M6 11l6-6 6 6" /></svg>
                  </button>
                  <button
                    class="icon-btn icon-btn-xs"
                    type="button"
                    :disabled="index === day.attractions.length - 1"
                    :aria-label="t('result.days.moveDown')"
                    :title="t('result.days.moveDown')"
                    @click="moveStop(index, 1)"
                  >
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 5v14M6 13l6 6 6-6" /></svg>
                  </button>
                  <button
                    class="icon-btn icon-btn-xs"
                    type="button"
                    :aria-label="t('result.days.delete')"
                    :title="t('result.days.delete')"
                    style="color: var(--rose)"
                    @click="removeStop(index)"
                  >
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16M9 7V4.5h6V7M6.5 7l1 13h9l1-13M10 11v5.5M14 11v5.5" /></svg>
                  </button>
                </span>
              </div>
              <div class="facts">
                <span class="item">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="8.5" /><path d="M12 7.5V12l3 2" /></svg>
                  {{ t('result.days.stayLabel', { min: stop.visit_duration || 0 }) }}
                </span>
                <span class="item">
                  {{ t('result.days.ticket') }}
                  <span class="price" :class="{ 'is-free': toAmountNumber(stop.ticket_price) <= 0 }">
                    {{ toAmountNumber(stop.ticket_price) > 0 ? `¥${formatAmount(stop.ticket_price)}` : t('result.days.free') }}
                  </span>
                </span>
                <span v-if="stop.address" class="item">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 21s7-5.8 7-11a7 7 0 1 0-14 0c0 5.2 7 11 7 11z" /><circle cx="12" cy="10" r="2.2" /></svg>
                  {{ stop.address }}
                </span>
              </div>
              <p v-if="stop.description" class="desc">{{ stop.description }}</p>
              <div v-if="stop.reservation_required" class="reserve">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3.5l9 16h-18l9-16z" /><path d="M12 10v4.5M12 17.2v.3" /></svg>
                <span>
                  <strong>{{ t('result.days.reserveTitle') }}</strong>
                  <template v-if="stop.reservation_tips"> · {{ stop.reservation_tips }}</template>
                </span>
              </div>
            </div>
          </div>
        </article>
      </div>

      <!-- 餐饮 -->
      <template v-if="day.meals && day.meals.length">
        <div class="block-head">
          {{ t('result.days.mealsTitle') }}
          <span class="count">{{ t('result.days.mealsMeta', { count: day.meals.length, total: formatAmount(mealTotal) }) }}</span>
        </div>
        <div class="meals">
          <div v-for="(meal, index) in day.meals" :key="index" class="meal">
            <span class="type">{{ mealLabel(meal.type) }}</span>
            <span class="mname">{{ meal.name }}</span>
            <span v-if="meal.description" class="mdesc">{{ meal.description }}</span>
            <span v-if="toAmountNumber(meal.estimated_cost) > 0" class="mcost">
              {{ t('result.days.mealCost', { cost: formatAmount(meal.estimated_cost) }) }}
            </span>
          </div>
        </div>
      </template>

      <!-- 住宿 -->
      <template v-if="day.hotel">
        <div class="block-head">{{ t('result.days.hotelTitle') }}</div>
        <div class="hotel">
          <div>
            <div class="hotel-name">
              {{ day.hotel.name }}
              <span v-if="day.hotel.type" class="chip">{{ day.hotel.type }}</span>
            </div>
            <div class="hotel-meta">
              <span v-if="day.hotel.address">{{ day.hotel.address }}</span>
              <span v-if="day.hotel.distance" class="muted">{{ day.hotel.distance }}</span>
            </div>
          </div>
          <div class="hotel-price">
            <div class="num">¥{{ formatAmount(day.hotel.estimated_cost) }}<span class="per">{{ t('result.days.perNight') }}</span></div>
            <div class="per">{{ t('result.days.hotelRange', { range: day.hotel.price_range || '—', rating: day.hotel.rating || '—' }) }}</div>
          </div>
        </div>
      </template>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { message } from 'ant-design-vue'
import PhotoPlate from '@/components/PhotoPlate.vue'
import { formatAmount, formatLongDate, formatWeekday, localeTagOf, roundAmount, toAmountNumber } from '@/utils/format'
import { recalculateBudgetTotals } from '@/utils/budget'
import type { DayPlan, TripPlan, WeatherInfo } from '@/types'

const props = defineProps<{
  plan: TripPlan
  selectedDay: number
  editMode: boolean
}>()
const emit = defineEmits<{
  'update:selectedDay': [value: number]
}>()

const { t, te, locale } = useI18n()
const tag = computed(() => localeTagOf(String(locale.value)))

const days = computed<DayPlan[]>(() => props.plan.days || [])
const activeIndex = computed(() => {
  if (props.selectedDay >= 0 && props.selectedDay < days.value.length) return props.selectedDay
  return 0
})
const day = computed<DayPlan | null>(() => days.value[activeIndex.value] || null)

const totalAttractions = computed(() =>
  days.value.reduce((sum, d) => sum + (d.attractions?.length || 0), 0)
)
const totalMeals = computed(() =>
  days.value.reduce((sum, d) => sum + (d.meals?.length || 0), 0)
)

const weatherAt = (index: number): WeatherInfo | null => {
  const list = props.plan.weather_info || []
  return list[index] || null
}
const currentWeather = computed<WeatherInfo | null>(() => weatherAt(activeIndex.value))

const weekdayLong = computed(() => {
  if (!day.value) return ''
  return formatWeekday(day.value.date, tag.value, 'long')
})

const tabSub = (d: DayPlan): string => {
  const parts = [formatLongDate(d.date, tag.value), formatWeekday(d.date, tag.value, 'short')]
  parts.push(t('result.days.tabLabel', { stations: d.attractions?.length || 0 }))
  return parts.filter(Boolean).join(' · ')
}

const mealTotal = computed(() => {
  if (!day.value) return 0
  return roundAmount((day.value.meals || []).reduce((sum, m) => sum + toAmountNumber(m.estimated_cost), 0))
})

const mealLabel = (type: string): string => {
  const raw = String(type || '').trim()
  if (!raw) return ''
  const key = `result.days.meals.${raw.toLowerCase()}`
  return te(key) ? t(key) : raw
}

const select = (index: number) => emit('update:selectedDay', index)

const moveStop = (index: number, delta: number) => {
  const attractions = day.value?.attractions
  if (!attractions) return
  const target = index + delta
  if (target < 0 || target >= attractions.length) return
  const [moved] = attractions.splice(index, 1)
  attractions.splice(target, 0, moved)
  message.success(t('result.messages.attractionMoved'))
}

const removeStop = (index: number) => {
  const current = day.value
  if (!current) return
  if (current.attractions.length <= 1) {
    message.warning(t('result.messages.keepOneAttraction'))
    return
  }
  current.attractions.splice(index, 1)
  recalculateBudgetTotals(props.plan)
  message.success(t('result.messages.attractionDeleted'))
}
</script>

<style scoped>
.row-actions .icon-btn {
  border: 1px solid var(--line);
  background: rgba(255, 255, 255, 0.02);
}
</style>
