<template>
  <div class="home-page">
    <TopBar @open-settings="settingsOpen = true">
      <a class="btn btn-primary btn-sm" href="#slip">{{ t('home.ctaNav') }}</a>
    </TopBar>

    <main class="home-main">
      <svg class="contours" viewBox="0 0 1280 900" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
        <g fill="none" stroke="rgba(242,236,222,0.05)" stroke-width="1.1">
          <path d="M-80 700 C 150 610, 330 750, 560 650 S 880 510, 1080 610 S 1300 650, 1400 570" />
          <path d="M-80 740 C 150 650, 330 790, 560 690 S 880 550, 1080 650 S 1300 690, 1400 610" />
          <path d="M-80 780 C 150 690, 330 830, 560 730 S 880 590, 1080 690 S 1300 730, 1400 650" />
          <path d="M-80 820 C 150 730, 330 870, 560 770 S 880 630, 1080 730 S 1300 770, 1400 690" />
          <path d="M-80 660 C 150 570, 330 710, 560 610 S 880 470, 1080 570 S 1300 610, 1400 530" />
          <path d="M-80 620 C 150 530, 330 670, 560 570 S 880 430, 1080 530 S 1300 570, 1400 490" />
        </g>
        <g fill="none" stroke="rgba(255,138,61,0.22)" stroke-width="1.4" stroke-dasharray="2 7" stroke-linecap="round">
          <path d="M 520 96 C 610 150, 700 90, 800 130 S 980 150, 1060 104" />
        </g>
        <circle cx="520" cy="96" r="3.5" fill="#ff8a3d" />
        <circle cx="1060" cy="104" r="3.5" fill="#ff8a3d" />
      </svg>

      <section class="hero">
        <div class="glow"></div>
        <div class="hero-copy">
          <span class="eyebrow">
            <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2l1.9 5.6L19.5 9.5l-5.6 1.9L12 17l-1.9-5.6L4.5 9.5l5.6-1.9L12 2z" /></svg>
            {{ t('home.eyebrow') }}
          </span>
          <h1 class="hero-title">
            <span class="line">{{ t('home.titleLine1') }}</span>
            <span class="line">{{ t('home.titleLine2') }}
              <svg viewBox="0 0 210 14" fill="none" preserveAspectRatio="none" aria-hidden="true">
                <path d="M3 9 C 40 3, 80 12, 120 7 S 180 4, 207 8" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" />
              </svg>
            </span>
          </h1>
          <p class="hero-desc">{{ t('home.desc') }}</p>
          <div class="hero-actions">
            <a class="btn btn-primary" href="#slip">
              {{ t('home.ctaStart') }}
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
            </a>
            <a class="btn btn-ghost" href="#history">{{ t('home.ctaHistory') }}</a>
          </div>
          <div class="hero-facts">
            <span>{{ t('home.facts.history', { count: historyItems.length }) }}</span>
            <span>{{ t('home.facts.blocks') }}</span>
          </div>
        </div>

        <!-- 出发单 -->
        <form class="slip" id="slip" :aria-label="t('home.slip.title')" novalidate @submit.prevent="handleSubmit">
          <div class="slip-head">
            <div class="slip-title">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6.5h16v11H4z" /><path d="M4 6.5l8 6 8-6" /></svg>
              {{ t('home.slip.title') }}
            </div>
            <span class="slip-no">{{ slipNo }}</span>
          </div>

          <!-- 规划进度 -->
          <div
            v-if="phase === 'running' || phase === 'submitting' || phase === 'done'"
            class="plan-progress"
            role="status"
            aria-live="polite"
          >
            <div class="progress-head">
              <span class="progress-num">{{ progress }}<small>%</small></span>
              <span class="progress-text">{{ progressMessage || t('home.progress.title') }}</span>
            </div>
            <div class="progress-track" role="progressbar" :aria-valuenow="progress" aria-valuemin="0" aria-valuemax="100">
              <div class="progress-fill" :style="{ width: `${progress}%` }"></div>
            </div>
            <div class="progress-steps">
              <div
                v-for="(key, index) in PROGRESS_STEPS"
                :key="key"
                class="progress-step"
                :class="{ 'is-done': index < activeStep, 'is-active': index === activeStep && phase !== 'done' }"
              >
                <span class="dot"></span>{{ t(`home.progress.steps.${key}`) }}
              </div>
            </div>
            <div class="progress-meta">
              <span>{{ t('home.progress.leaveHint') }}</span>
              <code v-if="taskId">{{ t('home.progress.taskCode', { code: taskId }) }}</code>
            </div>
          </div>

          <!-- 表单 -->
          <template v-else>
            <div v-if="phase === 'failed'" class="slip-error" role="alert" style="margin-top: 12px">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3.5l9 16h-18l9-16z" /><path d="M12 10v4.5M12 17.2v.3" /></svg>
              <span style="flex: 1"><strong>{{ t('home.progress.failedTitle') }}</strong> · {{ errorMessage }}</span>
              <button class="link-btn" type="button" style="color: var(--rose)" @click="handleSubmit">{{ t('home.progress.retry') }}</button>
            </div>

            <div class="step-head">
              <span class="step-no">01</span><span class="step-title">{{ t('home.slip.step1') }}</span>
            </div>

            <div v-for="(row, index) in cities" :key="index" class="city-row">
              <div>
                <label class="field-label" :for="`city-input-${index}`">
                  {{ index === 0 ? t('home.slip.cityLabel') : t('home.slip.cityN', { n: index + 1 }) }}
                </label>
                <input
                  :id="`city-input-${index}`"
                  :ref="(el) => setCityInputRef(el, index)"
                  v-model="row.city"
                  class="input"
                  :class="{ 'is-error': Boolean(errors.cities) }"
                  type="text"
                  autocomplete="off"
                  :placeholder="t('home.slip.cityPlaceholder')"
                  :aria-invalid="Boolean(errors.cities)"
                  @input="errors.cities = ''"
                />
              </div>
              <div>
                <label class="field-label" :for="`city-days-${index}`">{{ t('home.slip.stayLabel') }}</label>
                <div class="stepper" :class="{ 'is-error': Boolean(errors.days) }" :id="`city-days-${index}`">
                  <button
                    type="button"
                    :aria-label="t('home.slip.decreaseDay')"
                    :disabled="row.days <= 1"
                    @click="changeDays(index, -1)"
                  >−</button>
                  <span class="val">{{ row.days }}</span>
                  <span class="unit">{{ t('home.slip.dayUnit') }}</span>
                  <button
                    type="button"
                    :aria-label="t('home.slip.increaseDay')"
                    :disabled="row.days >= 15"
                    @click="changeDays(index, 1)"
                  >+</button>
                </div>
              </div>
              <button
                v-if="cities.length > 1"
                class="city-remove"
                type="button"
                :aria-label="t('home.slip.removeCity', { index: index + 1 })"
                @click="removeCity(index)"
              >
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg>
              </button>
              <span v-else></span>
            </div>
            <p v-if="errors.cities" class="field-error" role="alert">{{ errors.cities }}</p>
            <p v-if="errors.days" class="field-error" role="alert">{{ errors.days }}</p>

            <button
              class="add-city"
              type="button"
              :disabled="cities.length >= MAX_CITIES"
              @click="addCity"
            >
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M12 5v14M5 12h14" /></svg>
              {{ cities.length >= MAX_CITIES ? t('home.slip.maxCity') : t('home.slip.addCity') }}
            </button>

            <div class="row-2" style="margin-top: 10px">
              <div>
                <label class="field-label" for="start-date-input">{{ t('home.slip.startLabel') }}</label>
                <div ref="startDateWrapRef" class="input date-wrap" :class="{ 'is-error': Boolean(errors.startDate) }">
                  <a-date-picker
                    id="start-date-input"
                    v-model:value="startDate"
                    value-format="YYYY-MM-DD"
                    format="YYYY-MM-DD"
                    :bordered="false"
                    :allow-clear="false"
                    :input-read-only="false"
                    :disabled-date="disabledDate"
                    :placeholder="t('home.slip.startPlaceholder')"
                    style="flex: 1"
                    @change="errors.startDate = ''"
                  />
                </div>
                <p v-if="errors.startDate" class="field-error" role="alert">{{ errors.startDate }}</p>
              </div>
              <div>
                <span class="field-label">{{ t('home.slip.endLabel') }}</span>
                <div class="input is-readonly">
                  {{ endDate ? t('home.slip.endReadonly', { date: endDate, days: totalDays }) : t('home.slip.endPlaceholder') }}
                </div>
              </div>
            </div>

            <div class="row-2" style="margin-top: 10px">
              <div>
                <span class="field-label">{{ t('home.slip.transportLabel') }}</span>
                <div class="seg" role="group" :aria-label="t('home.slip.transportLabel')">
                  <button
                    v-for="option in TRANSPORT_OPTIONS"
                    :key="option.value"
                    type="button"
                    :class="{ 'is-on': transportation === option.value }"
                    :aria-pressed="transportation === option.value"
                    @click="transportation = option.value"
                  >{{ t(option.labelKey) }}</button>
                </div>
              </div>
              <div>
                <span class="field-label">{{ t('home.slip.accommodationLabel') }}</span>
                <div class="seg" role="group" :aria-label="t('home.slip.accommodationLabel')">
                  <button
                    v-for="option in ACCOMMODATION_OPTIONS"
                    :key="option.value"
                    type="button"
                    :class="{ 'is-on': accommodation === option.value }"
                    :aria-pressed="accommodation === option.value"
                    @click="accommodation = option.value"
                  >{{ t(option.labelKey) }}</button>
                </div>
              </div>
            </div>

            <div class="step-head">
              <span class="step-no">02</span><span class="step-title">{{ t('home.slip.step2') }}</span>
              <span class="step-extra">{{ t('home.slip.interestsSelected', { count: preferences.length }) }}</span>
            </div>
            <div class="chip-row" role="group" :aria-label="t('home.slip.step2')">
              <button
                v-for="option in INTEREST_OPTIONS"
                :key="option.value"
                type="button"
                class="interest"
                :class="{ 'is-on': preferences.includes(option.value) }"
                :aria-pressed="preferences.includes(option.value)"
                @click="togglePreference(option.value)"
              >
                <svg class="tick" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>
                {{ t(option.labelKey) }}
              </button>
            </div>

            <div class="step-head">
              <span class="step-no">03</span><span class="step-title">{{ t('home.slip.step3') }}</span>
              <span class="step-extra">{{ t('home.slip.optional') }}</span>
            </div>
            <textarea
              v-model="freeText"
              class="input"
              rows="2"
              :aria-label="t('home.slip.step3')"
              :placeholder="t('home.slip.freeTextPlaceholder')"
            ></textarea>

            <div class="slip-submit">
              <button class="btn btn-primary" type="submit">
                {{ t('home.slip.submit') }}
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
              </button>
              <span class="slip-hint">{{ t('home.slip.hint') }}</span>
            </div>
          </template>
        </form>
      </section>

      <!-- 历史计划 -->
      <section class="history" id="history">
        <div class="history-head">
          <h2 class="sec-title">{{ t('home.history.title') }}</h2>
          <span class="sec-meta">{{ t('home.history.meta', { count: historyItems.length }) }}</span>
          <div class="sec-spacer"></div>
          <button class="btn btn-ghost btn-sm" type="button" :disabled="historyLoading" @click="loadHistory">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 11a8 8 0 1 0-2.3 6" /><path d="M20 4v7h-7" /></svg>
            {{ t('common.refresh') }}
          </button>
        </div>
        <div class="history-list">
          <div v-if="historyLoading && historyItems.length === 0" class="history-state">
            <span class="state-spinner" style="width: 16px; height: 16px; border-width: 2px"></span>
            {{ t('home.history.loading') }}
          </div>
          <div v-else-if="historyError" class="history-state" role="alert">
            {{ t('home.history.loadFailed') }}
            <button class="link-btn" type="button" @click="loadHistory">{{ t('common.retry') }}</button>
          </div>
          <div v-else-if="historyItems.length === 0" class="history-state">{{ t('home.history.empty') }}</div>
          <template v-else>
            <a
              v-for="item in historyItems"
              :key="item.plan_id"
              class="history-row"
              :href="`/result/${item.plan_id}`"
              @click.prevent="openHistory(item)"
            >
              <span class="h-city">{{ item.city }} <span class="h-days">{{ t('common.dayCount', { count: item.travel_days }) }}</span></span>
              <span class="h-dates">{{ formatShortDate(item.start_date) }} → {{ formatShortDate(item.end_date) }}</span>
              <span class="h-summary">{{ summaryText(item) }}</span>
              <span class="h-updated">{{ formatHistoryTime(item.updated_at, localeTag) }}</span>
              <span class="btn btn-ghost btn-sm">
                {{ t('home.history.open') }}
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
              </span>
            </a>
          </template>
        </div>
      </section>
    </main>

    <SettingsModal v-model:open="settingsOpen" />
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import dayjs, { type Dayjs } from 'dayjs'
import TopBar from '@/components/TopBar.vue'
import SettingsModal from '@/components/SettingsModal.vue'
import {
  ApiError,
  getTaskStatus,
  getTripHistory,
  submitTripPlan,
  subscribeTask,
} from '@/services/api'
import { getCurrentLocale } from '@/i18n'
import { addDays, formatHistoryTime, formatShortDate, localeTagOf } from '@/utils/format'
import type { CityStay, TripFormData, TripHistoryItem, TripPlanResponse, TripTaskEvent } from '@/types'

const router = useRouter()
const route = useRoute()
const { t, locale } = useI18n()

const MAX_CITIES = 5
const PROGRESS_STEPS = ['research', 'planning', 'validate', 'graph'] as const

const TRANSPORT_OPTIONS = [
  { value: '公共交通', labelKey: 'home.slip.transport.public' },
  { value: '自驾', labelKey: 'home.slip.transport.drive' },
  { value: '步行', labelKey: 'home.slip.transport.walk' },
  { value: '混合', labelKey: 'home.slip.transport.mixed' },
]

const ACCOMMODATION_OPTIONS = [
  { value: '经济型酒店', labelKey: 'home.slip.accommodation.budget' },
  { value: '舒适型酒店', labelKey: 'home.slip.accommodation.comfort' },
  { value: '豪华酒店', labelKey: 'home.slip.accommodation.luxury' },
  { value: '民宿', labelKey: 'home.slip.accommodation.homestay' },
]

const INTEREST_OPTIONS = [
  { value: '历史文化', labelKey: 'home.slip.interests.history' },
  { value: '自然风光', labelKey: 'home.slip.interests.nature' },
  { value: '美食', labelKey: 'home.slip.interests.food' },
  { value: '购物', labelKey: 'home.slip.interests.shopping' },
  { value: '艺术', labelKey: 'home.slip.interests.art' },
  { value: '休闲', labelKey: 'home.slip.interests.leisure' },
]

// ============ 表单状态 ============
const cities = reactive<CityStay[]>([{ city: '', days: 2 }])
const startDate = ref<string | null>(null)
const transportation = ref('公共交通')
const accommodation = ref('经济型酒店')
const preferences = ref<string[]>([])
const freeText = ref('')

const errors = reactive({ cities: '', startDate: '', days: '' })
const cityInputs = ref<Array<HTMLInputElement | null>>([])
const startDateWrapRef = ref<HTMLElement | null>(null)

const setCityInputRef = (el: unknown, index: number) => {
  cityInputs.value[index] = el instanceof HTMLInputElement ? el : null
}

const localeTag = computed(() => localeTagOf(String(locale.value)))
const totalDays = computed(() => cities.reduce((sum, row) => sum + (row.days || 1), 0))
const endDate = computed(() => (startDate.value ? addDays(startDate.value, totalDays.value - 1) : null))
const slipNo = computed(() => {
  const firstCity = cities.find((row) => row.city.trim())?.city.trim() || '—'
  return t('home.slip.no', { date: startDate.value || '····-··-··', city: firstCity })
})

const disabledDate = (current: Dayjs): boolean => {
  if (!current) return false
  return current.isBefore(dayjs().startOf('day'))
}

const addCity = () => {
  if (cities.length >= MAX_CITIES) return
  cities.push({ city: '', days: 2 })
}

const removeCity = (index: number) => {
  if (cities.length <= 1) return
  cities.splice(index, 1)
  cityInputs.value.splice(index, 1)
}

const changeDays = (index: number, delta: number) => {
  const row = cities[index]
  if (!row) return
  row.days = Math.min(15, Math.max(1, row.days + delta))
  errors.days = ''
}

const togglePreference = (value: string) => {
  const at = preferences.value.indexOf(value)
  if (at === -1) preferences.value.push(value)
  else preferences.value.splice(at, 1)
}

// ============ 校验与提交 ============
const scrollAndFocus = (target: HTMLElement | null, container?: HTMLElement | null) => {
  const el = target || container
  el?.scrollIntoView({ block: 'center', behavior: 'smooth' })
  ;(target || container?.querySelector('input') || container)?.focus?.()
}

const validate = (): boolean => {
  errors.cities = ''
  errors.startDate = ''
  errors.days = ''

  if (!cities.some((row) => row.city.trim())) {
    errors.cities = t('home.slip.errors.cityRequired')
  }
  if (cities.some((row) => row.days < 1 || row.days > 15)) {
    errors.days = t('home.slip.errors.daysRange')
  } else if (totalDays.value > 30) {
    errors.days = t('home.slip.errors.daysTooLong')
  }
  if (!startDate.value) {
    errors.startDate = t('home.slip.errors.startDateRequired')
  }

  if (errors.cities || errors.startDate || errors.days) {
    void nextTick(() => {
      if (errors.cities) {
        const firstEmpty = cities.findIndex((row) => !row.city.trim())
        scrollAndFocus(cityInputs.value[Math.max(0, firstEmpty)])
      } else if (errors.startDate) {
        scrollAndFocus(null, startDateWrapRef.value)
      } else {
        document.getElementById('city-days-0')?.scrollIntoView({ block: 'center', behavior: 'smooth' })
      }
    })
    return false
  }
  return true
}

// ============ 规划任务 ============
type Phase = 'idle' | 'submitting' | 'running' | 'done' | 'failed'
const phase = ref<Phase>('idle')
const progress = ref(0)
const progressMessage = ref('')
const progressStage = ref('')
const taskId = ref('')
const errorMessage = ref('')

const activeStep = computed(() => {
  const stage = progressStage.value
  if (stage === 'completed' || phase.value === 'done') return PROGRESS_STEPS.length
  if (stage === 'graph_building') return 3
  if (stage === 'planning') return progress.value >= 90 ? 2 : 1
  if (['attraction_search', 'weather_search', 'hotel_search'].includes(stage)) return 0
  if (stage === 'failed') return -1
  if (stage === 'submitted' || stage === 'initializing') return 0
  return progress.value >= 95 ? 3 : progress.value >= 80 ? 1 : 0
})

const applyTaskEvent = (event: TripTaskEvent) => {
  if (event.task_id) taskId.value = event.task_id
  if (Number.isFinite(event.progress)) {
    progress.value = Math.max(0, Math.min(100, Math.round(event.progress)))
  }
  if (event.stage) progressStage.value = event.stage
  progressMessage.value = event.message || ''
}

const failTask = (reason: string) => {
  phase.value = 'failed'
  errorMessage.value = reason || t('api.generateTripPlanFailed')
  void router.replace({ query: {} })
}

const finishTask = async (result: TripPlanResponse | null | undefined) => {
  if (result?.success && result.data) {
    progress.value = 100
    progressStage.value = 'completed'
    progressMessage.value = t('home.progress.done')
    phase.value = 'done'
    const planId = result.plan_id || taskId.value
    await router.push(`/result/${planId}`)
    return
  }
  failTask(result?.message || t('api.generateTripPlanFailed'))
}

const followTask = async (id: string) => {
  phase.value = 'running'
  try {
    const result = await subscribeTask(id, { onEvent: applyTaskEvent })
    await finishTask(result)
  } catch (error) {
    // 连接中断时用状态接口兜底确认最终结果
    try {
      const status = await getTaskStatus(id)
      if (status.status === 'completed' && status.result) {
        await finishTask(status.result)
        return
      }
      if (status.status === 'failed') {
        failTask(status.error || t('api.generateTripPlanFailed'))
        return
      }
    } catch {
      /* 状态接口也失败则按原错误提示 */
    }
    failTask((error as Error).message)
  }
}

const handleSubmit = async () => {
  if (phase.value === 'submitting' || phase.value === 'running' || phase.value === 'done') return
  if (!validate()) return

  const citiesPayload: CityStay[] = cities
    .filter((row) => row.city.trim())
    .map((row) => ({ city: row.city.trim(), days: row.days }))

  const requestData: TripFormData = {
    city: citiesPayload[0].city,
    cities: citiesPayload,
    start_date: startDate.value!,
    end_date: endDate.value!,
    travel_days: totalDays.value,
    transportation: transportation.value,
    accommodation: accommodation.value,
    preferences: [...preferences.value],
    free_text_input: freeText.value.trim(),
    language: getCurrentLocale(),
  }

  phase.value = 'submitting'
  errorMessage.value = ''
  progress.value = 5
  progressMessage.value = ''
  progressStage.value = 'submitted'

  try {
    const task = await submitTripPlan(requestData)
    taskId.value = task.task_id
    progress.value = Math.max(progress.value, 5)
    void router.replace({ query: { planning: task.task_id } })
    await followTask(task.task_id)
  } catch (error) {
    failTask((error as Error).message)
  }
}

const resumeFromQuery = async (pendingId: string) => {
  phase.value = 'running'
  taskId.value = pendingId
  progress.value = 5
  progressStage.value = 'submitted'
  try {
    const status = await getTaskStatus(pendingId)
    if (status.status === 'completed' && status.result) {
      await finishTask(status.result)
      return
    }
    if (status.status === 'failed') {
      failTask(status.error || t('api.generateTripPlanFailed'))
      return
    }
    if (status.stage) progressStage.value = status.stage
    if (Number.isFinite(status.progress)) progress.value = Math.max(5, Math.round(status.progress ?? 0))
    progressMessage.value = status.progress_text || status.message || ''
    await followTask(pendingId)
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      phase.value = 'idle'
      void router.replace({ query: {} })
      return
    }
    failTask((error as Error).message)
  }
}

// ============ 历史计划 ============
const historyItems = ref<TripHistoryItem[]>([])
const historyLoading = ref(false)
const historyError = ref('')

const loadHistory = async () => {
  historyLoading.value = true
  historyError.value = ''
  try {
    historyItems.value = await getTripHistory(8)
  } catch (error) {
    historyError.value = (error as Error).message || t('home.history.loadFailed')
  } finally {
    historyLoading.value = false
  }
}

const summaryText = (item: TripHistoryItem): string => {
  const raw = String(item.overall_suggestions || '').replace(/\s+/g, ' ').trim()
  return raw
}

const openHistory = (item: TripHistoryItem) => {
  router.push(`/result/${item.plan_id}`)
}

// ============ 设置及其他 ============
const settingsOpen = ref(false)

onMounted(() => {
  void loadHistory()
  const pendingId = String(route.query.planning || '').trim()
  if (pendingId) void resumeFromQuery(pendingId)
})
</script>

<style scoped>
input.input,
textarea.input {
  display: block;
  outline: none;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}
input.input:focus,
textarea.input:focus {
  border-color: var(--amber);
  box-shadow: 0 0 0 3px rgba(255, 138, 61, 0.16);
}
.stepper.is-error {
  border-color: var(--rose);
  box-shadow: 0 0 0 2px rgba(240, 112, 92, 0.15);
}
.date-wrap {
  padding: 0 8px 0 4px;
}
.date-wrap :deep(.ant-picker) {
  background: transparent;
  box-shadow: none;
  border: none;
  padding: 0 4px;
  height: 36px;
  width: 100%;
}
.date-wrap :deep(.ant-picker-input > input) {
  color: var(--text);
  font-size: 14px;
  font-family: inherit;
}
.date-wrap :deep(.ant-picker-input > input::placeholder) {
  color: var(--text-3);
}
.date-wrap :deep(.ant-picker-suffix) {
  color: var(--text-3);
}
.date-wrap :deep(.ant-picker:focus-visible) {
  outline: none;
}
.date-wrap:focus-within {
  border-color: var(--amber);
  box-shadow: 0 0 0 3px rgba(255, 138, 61, 0.16);
}
.hero-facts span {
  white-space: nowrap;
}
.slip-error .link-btn {
  white-space: nowrap;
  flex: none;
}
</style>
