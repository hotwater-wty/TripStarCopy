<template>
  <div class="result-page">
    <TopBar :context="contextText" @open-settings="settingsOpen = true">
      <template v-if="plan">
        <button class="btn btn-ghost btn-sm btn-amber-ink" type="button" aria-haspopup="dialog" @click="chatOpen = true">
          <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2l1.9 5.6L19.5 9.5l-5.6 1.9L12 17l-1.9-5.6L4.5 9.5l5.6-1.9L12 2z" /></svg>
          {{ t('result.topbar.ask') }}
        </button>
        <template v-if="editMode">
          <button class="btn btn-ghost btn-sm" type="button" :disabled="saving" @click="cancelEdit">
            {{ t('result.cancelEdit') }}
          </button>
          <button class="btn btn-primary btn-sm" type="button" :disabled="saving" @click="saveEdit">
            <svg v-if="!saving" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>
            {{ saving ? t('result.saving') : t('result.saveChanges') }}
          </button>
        </template>
        <template v-else>
          <button class="btn btn-ghost btn-sm" type="button" @click="enterEdit">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20h4L19 9a2.8 2.8 0 0 0-4-4L4 16v4z" /><path d="M13.5 6.5l4 4" /></svg>
            {{ t('result.editTrip') }}
          </button>
          <button class="btn btn-primary btn-sm" type="button" :disabled="exporting" @click="handleExport">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12M7 10l5 5 5-5M4 20h16" /></svg>
            {{ exporting ? t('result.topbar.exporting') : t('result.exportImage') }}
          </button>
        </template>
      </template>
    </TopBar>

    <!-- 状态面板：加载 / 生成中 / 错误 -->
    <div v-if="!plan" class="state-panel">
      <template v-if="errorState">
        <svg class="state-glyph" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <circle cx="12" cy="12" r="9" />
          <path d="M12 7.5v5.5M12 16.4v.3" />
        </svg>
        <h2>{{ errorState === 'notfound' ? t('result.notFoundTitle') : t('result.failedTitle') }}</h2>
        <p>{{ errorState === 'notfound' ? t('result.notFoundDesc') : (errorMessage || t('result.failedDesc')) }}</p>
        <div class="state-actions">
          <button v-if="errorState !== 'notfound'" class="btn btn-ghost" type="button" @click="loadPlan">
            {{ t('common.retry') }}
          </button>
          <router-link class="btn btn-primary" to="/">{{ t('result.backCreate') }}</router-link>
        </div>
      </template>
      <template v-else-if="processing">
        <span class="state-spinner"></span>
        <h2>{{ t('result.processingPlan') }}</h2>
        <p>{{ progressMessage || t('home.progress.title') }} · {{ progress }}%</p>
        <div class="progress-track" style="width: 300px" role="progressbar" :aria-valuenow="progress" aria-valuemin="0" aria-valuemax="100">
          <div class="progress-fill" :style="{ width: `${progress}%` }"></div>
        </div>
      </template>
      <template v-else>
        <span class="state-spinner"></span>
        <h2>{{ t('common.loading') }}</h2>
        <p>{{ t('result.loadingPlan') }}</p>
      </template>
    </div>

    <!-- 结果主体 -->
    <div v-else class="result-shell">
      <aside class="sidenav">
        <nav>
          <a class="sidenav-item" :class="{ 'is-active': activeSection === 'overview' }" href="#sec-overview" :aria-current="activeSection === 'overview' ? 'location' : undefined" @click.prevent="jumpTo('overview')">
            <svg class="sidenav-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9" /><path d="M15.5 8.5l-2.2 5-5 2.2 2.2-5 5-2.2z" /></svg>
            {{ t('result.sidebar.overview') }}
          </a>
          <a class="sidenav-item" :class="{ 'is-active': activeSection === 'days' }" href="#sec-days" :aria-current="activeSection === 'days' ? 'location' : undefined" @click.prevent="jumpTo('days')">
            <svg class="sidenav-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3.5" y="5" width="17" height="15" rx="2.5" /><path d="M3.5 10h17M8 3v4M16 3v4" /></svg>
            {{ t('result.sidebar.days') }}
            <span class="sidenav-count">{{ t('common.dayCount', { count: plan.days.length }) }}</span>
          </a>
          <a class="sidenav-item" :class="{ 'is-active': activeSection === 'budget' }" href="#sec-budget" :aria-current="activeSection === 'budget' ? 'location' : undefined" @click.prevent="jumpTo('budget')">
            <svg class="sidenav-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="8.5" /><path d="M12 7.5v9M14.6 9.6c-.6-.9-1.5-1.3-2.6-1.3-1.5 0-2.6.8-2.6 1.9 0 2.7 5.4 1.3 5.4 4 0 1.1-1.1 2-2.8 2-1.3 0-2.4-.6-2.9-1.5" /></svg>
            {{ t('result.sidebar.budget') }}
            <span class="sidenav-count">¥{{ formatAmount(totalBudget) }}</span>
          </a>
          <a class="sidenav-item" :class="{ 'is-active': activeSection === 'map' }" href="#sec-map" :aria-current="activeSection === 'map' ? 'location' : undefined" @click.prevent="jumpTo('map')">
            <svg class="sidenav-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 21s7-5.8 7-11a7 7 0 1 0-14 0c0 5.2 7 11 7 11z" /><circle cx="12" cy="10" r="2.5" /></svg>
            {{ t('result.sidebar.map') }}
            <span class="sidenav-count">{{ stopCount }} {{ t('result.overview.stats.attractionsUnit') }}</span>
          </a>
          <a class="sidenav-item" :class="{ 'is-active': activeSection === 'weather' }" href="#sec-weather" :aria-current="activeSection === 'weather' ? 'location' : undefined" @click.prevent="jumpTo('weather')">
            <svg class="sidenav-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4" /><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M18.7 5.3l-1.6 1.6M6.9 17.1l-1.6 1.6" /></svg>
            {{ t('result.sidebar.weather') }}
            <span class="sidenav-count">{{ t('common.dayCount', { count: plan.weather_info?.length || 0 }) }}</span>
          </a>
          <a class="sidenav-item" :class="{ 'is-active': activeSection === 'graph' }" href="#sec-graph" :aria-current="activeSection === 'graph' ? 'location' : undefined" @click.prevent="jumpTo('graph')">
            <svg class="sidenav-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="6" cy="6" r="2.5" /><circle cx="18" cy="9" r="2.5" /><circle cx="8" cy="18" r="2.5" /><path d="M8.2 7l7.4 1.4M7.2 8.4l.6 7.2M10.4 17.6l5.2-6.6" /></svg>
            {{ t('result.sidebar.graph') }}
          </a>
        </nav>
        <div class="sidenav-foot">
          <div class="plan-id-label">{{ t('result.sidebar.planId') }}</div>
          <div class="plan-id-row">
            <code :title="planId">{{ shortPlanId }}</code>
            <button
              class="icon-btn icon-btn-xs"
              type="button"
              style="margin-left: auto"
              :aria-label="t('result.sidebar.copyPlanId')"
              :title="copied ? t('common.copied') : t('common.copy')"
              @click="copyPlanId"
            >
              <svg v-if="!copied" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="9" width="11" height="11" rx="2" /><path d="M5 15V6a2 2 0 0 1 2-2h9" /></svg>
              <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="color: var(--jade)"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>
            </button>
          </div>
        </div>
      </aside>

      <main class="result-main">
        <div id="sec-overview" class="result-anchor">
          <OverviewSection v-model:activeDay="overviewDay" :plan="plan" @go-day="goDay" />
        </div>
        <div id="sec-days" class="result-anchor">
          <DaysSection v-model:selectedDay="daysSelected" :edit-mode="editMode" :plan="plan" />
        </div>
        <div id="sec-budget" class="result-anchor">
          <BudgetSection :edit-mode="editMode" :plan="plan" />
        </div>
        <div id="sec-map" class="result-anchor">
          <MapSection :key="mapReloadKey" :plan="plan" @open-settings="settingsOpen = true" />
        </div>
        <div id="sec-weather" class="result-anchor">
          <WeatherSection :plan="plan" />
        </div>
        <div id="sec-graph" class="result-anchor">
          <GraphSection :graph="result?.graph_data || null" />
        </div>
      </main>
    </div>

    <AIChatDrawer v-if="plan" v-model:open="chatOpen" :plan="plan" />
    <SettingsModal v-if="plan" v-model:open="settingsOpen" @saved="handleSettingsSaved" />
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { message } from 'ant-design-vue'
import TopBar from '@/components/TopBar.vue'
import SettingsModal from '@/components/SettingsModal.vue'
import AIChatDrawer from '@/components/AIChatDrawer.vue'
import OverviewSection from '@/components/result/OverviewSection.vue'
import DaysSection from '@/components/result/DaysSection.vue'
import BudgetSection from '@/components/result/BudgetSection.vue'
import MapSection from '@/components/result/MapSection.vue'
import WeatherSection from '@/components/result/WeatherSection.vue'
import GraphSection from '@/components/result/GraphSection.vue'
import { ApiError, getTaskStatus, subscribeTask, updateTripPlan } from '@/services/api'
import { exportPlanAsImage } from '@/utils/export'
import { formatAmount, roundAmount, toAmountNumber } from '@/utils/format'
import { recalculateBudgetTotals } from '@/utils/budget'
import type { TripPlan, TripPlanResponse } from '@/types'

const route = useRoute()
const { t } = useI18n()

const planId = computed(() => String(route.params.planId || '').trim())
const shortPlanId = computed(() => (planId.value.length > 12 ? `${planId.value.slice(0, 8)}…` : planId.value))

// ============ 加载与任务恢复 ============
const loading = ref(true)
const processing = ref(false)
const errorState = ref<'' | 'notfound' | 'failed'>('')
const errorMessage = ref('')
const result = ref<TripPlanResponse | null>(null)
const plan = ref<TripPlan | null>(null)
const progress = ref(0)
const progressMessage = ref('')
let loadToken = 0

const applyResult = (res: TripPlanResponse) => {
  if (!res || !res.data) {
    loading.value = false
    processing.value = false
    errorState.value = 'failed'
    errorMessage.value = res?.message || t('api.generateTripPlanFailed')
    plan.value = null
    return
  }
  result.value = res
  const cloned = JSON.parse(JSON.stringify(res.data)) as TripPlan
  cloned.days = Array.isArray(cloned.days) ? cloned.days : []
  cloned.weather_info = Array.isArray(cloned.weather_info) ? cloned.weather_info : []
  cloned.cities = Array.isArray(cloned.cities) ? cloned.cities : []
  cloned.days.forEach((day) => {
    day.attractions = Array.isArray(day.attractions) ? day.attractions : []
    day.meals = Array.isArray(day.meals) ? day.meals : []
  })
  if (!cloned.budget) recalculateBudgetTotals(cloned)
  plan.value = cloned
  editMode.value = false
  snapshot.value = null
  loading.value = false
  processing.value = false
  errorState.value = ''
  errorMessage.value = ''
  overviewDay.value = 0
  daysSelected.value = 0
  void nextTick(() => handleScroll())
}

const loadPlan = async () => {
  const token = ++loadToken
  const id = planId.value
  loading.value = true
  processing.value = false
  errorState.value = ''
  errorMessage.value = ''
  result.value = null
  plan.value = null
  progress.value = 0
  progressMessage.value = ''

  if (!id) {
    loading.value = false
    errorState.value = 'notfound'
    return
  }

  try {
    const status = await getTaskStatus(id)
    if (token !== loadToken) return

    if (status.status === 'completed' && status.result) {
      applyResult(status.result)
      return
    }
    if (status.status === 'failed') {
      loading.value = false
      errorState.value = 'failed'
      errorMessage.value = status.error || status.message || t('api.generateTripPlanFailed')
      return
    }

    // 任务仍在生成：通过 WebSocket 续订
    processing.value = true
    progress.value = Math.max(5, Math.round(status.progress ?? 0))
    progressMessage.value = status.progress_text || status.message || ''

    try {
      const res = await subscribeTask(id, {
        onEvent: (event) => {
          if (token !== loadToken) return
          if (Number.isFinite(event.progress)) {
            progress.value = Math.max(progress.value, Math.min(100, Math.round(event.progress)))
          }
          if (event.message) progressMessage.value = event.message
        },
      })
      if (token !== loadToken) return
      applyResult(res)
    } catch (streamError) {
      if (token !== loadToken) return
      try {
        const again = await getTaskStatus(id)
        if (token !== loadToken) return
        if (again.status === 'completed' && again.result) {
          applyResult(again.result)
          return
        }
      } catch { /* ignore */ }
      loading.value = false
      processing.value = false
      errorState.value = 'failed'
      errorMessage.value = (streamError as Error).message || t('result.failedDesc')
    }
  } catch (error) {
    if (token !== loadToken) return
    loading.value = false
    if (error instanceof ApiError && error.status === 404) {
      errorState.value = 'notfound'
    } else {
      errorState.value = 'failed'
      errorMessage.value = (error as Error).message || t('result.failedDesc')
    }
  }
}

// ============ 编辑与保存 ============
const editMode = ref(false)
const saving = ref(false)
const snapshot = ref<TripPlan | null>(null)

const enterEdit = () => {
  if (!plan.value || saving.value) return
  snapshot.value = JSON.parse(JSON.stringify(plan.value)) as TripPlan
  editMode.value = true
  message.info(t('result.messages.enterEditMode'))
}

const cancelEdit = () => {
  if (saving.value) return
  if (snapshot.value) plan.value = snapshot.value
  snapshot.value = null
  editMode.value = false
  message.info(t('result.messages.editCanceled'))
}

const saveEdit = async () => {
  if (!plan.value || saving.value) return
  saving.value = true
  snapshot.value = null
  try {
    const response = await updateTripPlan(planId.value, plan.value)
    if (response.result) {
      applyResult(response.result)
    } else {
      editMode.value = false
    }
    message.success(t('result.messages.saveSuccess'))
  } catch (error) {
    message.error(t('result.messages.saveFailed', { error: (error as Error).message || '' }))
  } finally {
    saving.value = false
  }
}

// ============ 区块导航 ============
const SECTIONS = ['overview', 'days', 'budget', 'map', 'weather', 'graph'] as const
type SectionId = (typeof SECTIONS)[number]
const activeSection = ref<SectionId>('overview')
const overviewDay = ref(0)
const daysSelected = ref(0)

const jumpTo = (id: SectionId) => {
  activeSection.value = id
  document.getElementById(`sec-${id}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

const goDay = (dayIndex: number) => {
  daysSelected.value = dayIndex
  jumpTo('days')
}

let ticking = false
const handleScroll = () => {
  if (!plan.value) return
  let current: SectionId = 'overview'
  SECTIONS.forEach((id) => {
    const el = document.getElementById(`sec-${id}`)
    if (el && el.getBoundingClientRect().top <= 130) current = id
  })
  activeSection.value = current
}
const onScroll = () => {
  if (ticking) return
  ticking = true
  requestAnimationFrame(() => {
    ticking = false
    handleScroll()
  })
}

// ============ 顶栏衍生信息 ============
const contextText = computed(() => {
  if (!plan.value) return ''
  const cities = (plan.value.cities || []).filter(Boolean)
  const city = cities.length > 1 ? cities.join(' → ') : plan.value.city || cities[0] || ''
  return t('topbar.contextPlan', { city, days: plan.value.days.length })
})

const stopCount = computed(() => {
  if (!plan.value) return 0
  return plan.value.days.reduce((sum, day) => sum + (day.attractions?.length || 0), 0)
})

const totalBudget = computed(() => {
  if (!plan.value) return 0
  let attraction = 0
  let hotel = 0
  let meal = 0
  plan.value.days.forEach((day) => {
    ;(day.attractions || []).forEach((a) => { attraction += toAmountNumber(a.ticket_price) })
    if (day.hotel) hotel += toAmountNumber(day.hotel.estimated_cost)
    ;(day.meals || []).forEach((m) => { meal += toAmountNumber(m.estimated_cost) })
  })
  const transport = toAmountNumber(plan.value.budget?.total_transportation)
  return roundAmount(attraction + hotel + meal + transport)
})

// ============ 其他操作 ============
const settingsOpen = ref(false)
const chatOpen = ref(false)
const copied = ref(false)
const exporting = ref(false)
const mapReloadKey = ref(0)

const copyPlanId = async () => {
  const id = planId.value
  if (!id) return
  try {
    await navigator.clipboard.writeText(id)
  } catch {
    const area = document.createElement('textarea')
    area.value = id
    area.style.position = 'fixed'
    area.style.opacity = '0'
    document.body.appendChild(area)
    area.select()
    try { document.execCommand('copy') } catch { /* ignore */ }
    area.remove()
  }
  copied.value = true
  message.success(t('common.copied'))
  setTimeout(() => { copied.value = false }, 1800)
}

const handleExport = async () => {
  if (!plan.value || exporting.value) return
  exporting.value = true
  try {
    await exportPlanAsImage(plan.value, planId.value)
    message.success(t('result.topbar.exportSuccess'))
  } catch (error) {
    message.error(t('result.topbar.exportFailed', { error: (error as Error).message || '' }))
  } finally {
    exporting.value = false
  }
}

const handleSettingsSaved = () => {
  mapReloadKey.value += 1
}

watch(planId, (next, prev) => {
  if (next !== prev) void loadPlan()
})

onMounted(() => {
  window.addEventListener('scroll', onScroll, { passive: true })
  void loadPlan()
})

onBeforeUnmount(() => {
  loadToken += 1
  window.removeEventListener('scroll', onScroll)
})
</script>

<style scoped>
.result-anchor {
  scroll-margin-top: 78px;
  padding-top: 4px;
}
.result-anchor + .result-anchor {
  margin-top: 52px;
}
</style>
