<template>
  <section class="result-section" aria-labelledby="weather-title">
    <div class="page-head">
      <div>
        <h1 id="weather-title" class="page-title">{{ t('result.weather.title') }}</h1>
        <p class="page-sub">{{ t('result.weather.meta', { days: weather.length }) }}</p>
      </div>
    </div>

    <div v-if="weather.length === 0" class="weather-empty">{{ t('result.weather.meta', { days: 0 }) }}</div>
    <div v-else class="weather-layout">
      <div class="weather-main">
        <div class="weather-main-head">
          <span class="weather-city">{{ current.city || plan.city }}</span>
          <span class="weather-date">{{ formatLongDate(current.date, tag) }}{{ weekday ? ` · ${weekday}` : '' }}</span>
        </div>
        <div class="weather-hero">
          <WeatherIcon class="weather-glyph" :kind="currentKind" />
          <div class="weather-temps">
            <div class="weather-big-temp">{{ current.day_temp }}<small>℃</small></div>
            <div class="weather-cond">
              {{ t('result.weather.day', { weather: current.day_weather || '—', temp: current.day_temp }) }}
              · {{ t('result.weather.night', { weather: current.night_weather || '—', temp: current.night_temp }) }}
            </div>
          </div>
        </div>
        <div class="weather-detail-row">
          <div class="weather-detail">
            <span class="lbl">{{ t('result.weather.wind') }}</span>
            <span class="val">{{ current.wind_direction || '—' }} {{ current.wind_power || '' }}</span>
          </div>
          <div class="weather-detail">
            <span class="lbl">{{ t('result.weather.nightWeather') }}</span>
            <span class="val">{{ current.night_weather || '—' }} {{ current.night_temp }}℃</span>
          </div>
        </div>
      </div>

      <div class="weather-days" role="tablist" :aria-label="t('result.weather.title')">
        <button
          v-for="(w, index) in weather"
          :key="index"
          class="weather-day"
          :class="{ 'is-active': index === activeIndex }"
          type="button"
          role="tab"
          :aria-selected="index === activeIndex"
          @click="activeIndex = index"
        >
          <WeatherIcon class="mini-glyph" :kind="kindOf(w.day_weather)" />
          <span class="wd">
            <span class="d1">{{ t('common.dayNumber', { day: index + 1 }) }} · {{ formatShortDate(w.date) }}</span>
            <span class="d2">{{ w.day_weather || '—' }} · {{ formatWeekday(w.date, tag, 'short') }}</span>
          </span>
          <span class="wt">{{ w.day_temp }}℃ ~ {{ w.night_temp }}℃</span>
        </button>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import WeatherIcon from '@/components/WeatherIcon.vue'
import { detectWeatherKind, formatLongDate, formatShortDate, formatWeekday, localeTagOf, type WeatherKind } from '@/utils/format'
import type { TripPlan, WeatherInfo } from '@/types'

const props = defineProps<{ plan: TripPlan }>()

const { t, locale } = useI18n()
const tag = computed(() => localeTagOf(String(locale.value)))

const weather = computed<WeatherInfo[]>(() => props.plan.weather_info || [])
const activeIndex = ref(0)

watch(weather, (list) => {
  if (activeIndex.value >= list.length) activeIndex.value = 0
})

const current = computed<WeatherInfo>(() => weather.value[activeIndex.value] || weather.value[0] || {
  date: props.plan.start_date,
  day_weather: '',
  night_weather: '',
  day_temp: 0,
  night_temp: 0,
  wind_direction: '',
  wind_power: '',
})

const kindOf = (text: string): WeatherKind => detectWeatherKind(text)
const currentKind = computed<WeatherKind>(() => kindOf(current.value.day_weather))
const weekday = computed(() => formatWeekday(current.value.date, tag.value, 'long'))
</script>

<style scoped>
.weather-empty {
  border: 1px dashed var(--line-2);
  border-radius: 16px;
  padding: 28px;
  text-align: center;
  color: var(--text-3);
  font-size: 13px;
}
</style>
