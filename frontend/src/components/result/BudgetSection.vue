<template>
  <section class="result-section" aria-labelledby="budget-title">
    <div class="page-head">
      <div>
        <h1 id="budget-title" class="page-title">{{ t('result.budget.title') }}</h1>
        <p class="page-sub">{{ editMode ? t('result.topbar.editModeHint') : t('result.budget.readonlyHint') }}</p>
      </div>
    </div>

    <!-- 总览 -->
    <div class="budget-head">
      <div class="budget-total-card">
        <div class="stat-label">{{ t('result.budget.total') }}</div>
        <div class="budget-total-value"><span class="currency">¥</span>{{ formatAmount(categoryTotals.total) }}</div>
        <div class="stat-note">{{ t('result.budget.count', { count: allItems.length }) }}</div>
      </div>
      <div class="budget-cats">
        <div v-for="cat in CATEGORY_META" :key="cat.type" class="budget-cat">
          <span class="label"><i :style="{ background: cat.color }"></i>{{ t(cat.labelKey) }}</span>
          <span class="value">¥{{ formatAmount(categoryTotals[cat.type]) }}</span>
        </div>
      </div>
    </div>

    <!-- 工具栏 -->
    <div class="budget-toolbar">
      <label class="field-label" for="budget-filter">{{ t('result.budget.filterLabel') }}</label>
      <select id="budget-filter" v-model="filterType" class="input">
        <option value="all">{{ t('result.budget.filterAll') }}</option>
        <option v-for="cat in CATEGORY_META" :key="cat.type" :value="cat.type">{{ t(cat.labelKey) }}</option>
      </select>
      <label class="field-label" for="budget-sort">{{ t('result.budget.sortLabel') }}</label>
      <select id="budget-sort" v-model="sortMode" class="input">
        <option value="amountDesc">{{ t('result.budget.sortAmountDesc') }}</option>
        <option value="amountAsc">{{ t('result.budget.sortAmountAsc') }}</option>
        <option value="dayAsc">{{ t('result.budget.sortDayAsc') }}</option>
        <option value="dayDesc">{{ t('result.budget.sortDayDesc') }}</option>
      </select>
      <div class="sec-spacer"></div>
      <span class="sec-meta">{{ t('result.budget.count', { count: visibleItems.length }) }}</span>
    </div>

    <div class="budget-layout" :class="{ 'no-side': !showPendingPanel }">
      <!-- 明细表 -->
      <div class="budget-table" role="table" :aria-label="t('result.budget.title')">
        <div class="budget-row is-head" role="row">
          <span role="columnheader">{{ t('result.budget.colType') }}</span>
          <span role="columnheader">{{ t('result.budget.colDay') }}</span>
          <span role="columnheader">{{ t('result.budget.colName') }}</span>
          <span role="columnheader" style="text-align: right">{{ t('result.budget.colAmount') }}</span>
          <span role="columnheader" style="text-align: right">{{ t('result.budget.colAction') }}</span>
        </div>
        <div v-if="visibleItems.length === 0" class="budget-empty">{{ t('result.budget.empty') }}</div>
        <div v-for="item in visibleItems" :key="item.id" class="budget-row" role="row">
          <span class="type-dot" role="cell">
            <i :style="{ background: typeColor(item.type) }"></i>{{ typeLabel(item.type) }}
          </span>
          <span class="day-cell" role="cell">{{ t('result.budget.dayCell', { day: item.dayNumber }) }}</span>
          <span class="name-cell" role="cell" :title="item.name">{{ item.name }}</span>
          <span class="amount-cell" role="cell">
            <template v-if="editingId === item.id">
              <span class="price-editor">
                <span class="prefix">¥</span>
                <input
                  ref="editorRef"
                  v-model="editingValue"
                  type="text"
                  inputmode="decimal"
                  :class="{ 'is-invalid': editingInvalid }"
                  :aria-label="t('result.budget.editPrice')"
                  @keydown.enter.prevent="confirmEdit(item)"
                  @keydown.esc.prevent="cancelEdit"
                  @blur="confirmEdit(item)"
                />
              </span>
            </template>
            <template v-else>¥{{ formatAmount(item.amount) }}</template>
          </span>
          <span class="action-cell" role="cell">
            <template v-if="editingId === item.id">
              <button
                class="icon-btn icon-btn-xs"
                type="button"
                :aria-label="t('result.budget.confirmPrice')"
                :title="t('result.budget.confirmPrice')"
                style="color: var(--jade)"
                @mousedown.prevent
                @click="confirmEdit(item)"
              >
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>
              </button>
              <button
                class="icon-btn icon-btn-xs"
                type="button"
                :aria-label="t('result.budget.cancelPrice')"
                :title="t('result.budget.cancelPrice')"
                @mousedown.prevent
                @click="cancelEdit"
              >
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg>
              </button>
            </template>
            <template v-else-if="editMode">
              <button
                class="icon-btn icon-btn-xs"
                type="button"
                :aria-label="t('result.budget.editPrice')"
                :title="t('result.budget.editPrice')"
                @click="startEdit(item)"
              >
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20h4L19 9a2.8 2.8 0 0 0-4-4L4 16v4z" /><path d="M13.5 6.5l4 4" /></svg>
              </button>
              <button
                v-if="item.type !== 'transport'"
                class="icon-btn icon-btn-xs"
                type="button"
                :aria-label="t('result.budget.deleteItem')"
                :title="t('result.budget.deleteItem')"
                style="color: var(--rose)"
                @click="removeItem(item)"
              >
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16M9 7V4.5h6V7M6.5 7l1 13h9l1-13M10 11v5.5M14 11v5.5" /></svg>
              </button>
            </template>
            <span v-else class="action-placeholder">—</span>
          </span>
        </div>
      </div>

      <!-- 待选项 -->
      <div v-if="showPendingPanel" class="pending-panel">
        <div class="pending-title">{{ t('result.budget.pendingTitle') }}</div>
        <div class="pending-hint">{{ t('result.budget.pendingHint') }}</div>
        <div v-if="pending.length === 0" class="pending-empty">{{ t('result.budget.pendingEmpty') }}</div>
        <div v-for="entry in pending" :key="entry.item.id" class="pending-item">
          <span class="pname" :title="entry.item.name">{{ entry.item.name }}</span>
          <span class="pamount">¥{{ formatAmount(entry.item.amount) }}</span>
          <button class="btn btn-ghost" type="button" @click="restorePending(entry)">{{ t('result.budget.restore') }}</button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { message } from 'ant-design-vue'
import { buildBudgetItems, recalculateBudgetTotals, type BudgetItem, type BudgetItemType } from '@/utils/budget'
import { formatAmount, roundAmount, toAmountNumber } from '@/utils/format'
import type { Attraction, Hotel, Meal, TripPlan } from '@/types'

const props = defineProps<{
  plan: TripPlan
  editMode: boolean
}>()

const { t, te } = useI18n()

const CATEGORY_META: Array<{ type: BudgetItemType; color: string; labelKey: string }> = [
  { type: 'attraction', color: '#ff8a3d', labelKey: 'result.budget.attraction' },
  { type: 'hotel', color: '#ffc46b', labelKey: 'result.budget.hotel' },
  { type: 'meal', color: '#5cc8ae', labelKey: 'result.budget.meal' },
  { type: 'transport', color: '#7bc0e8', labelKey: 'result.budget.transport' },
]

const filterType = ref<'all' | BudgetItemType>('all')
const sortMode = ref<'amountDesc' | 'amountAsc' | 'dayAsc' | 'dayDesc'>('dayAsc')

const mealLabel = (type: string): string => {
  const raw = String(type || '').trim()
  if (!raw) return ''
  const key = `result.days.meals.${raw.toLowerCase()}`
  return te(key) ? t(key) : raw
}

const allItems = computed<BudgetItem[]>(() => buildBudgetItems(props.plan, mealLabel))

const visibleItems = computed<BudgetItem[]>(() => {
  const filtered = filterType.value === 'all'
    ? [...allItems.value]
    : allItems.value.filter((item) => item.type === filterType.value)
  const sorted = [...filtered]
  switch (sortMode.value) {
    case 'amountDesc':
      sorted.sort((a, b) => b.amount - a.amount)
      break
    case 'amountAsc':
      sorted.sort((a, b) => a.amount - b.amount)
      break
    case 'dayDesc':
      sorted.sort((a, b) => b.dayIndex - a.dayIndex)
      break
    default:
      sorted.sort((a, b) => a.dayIndex - b.dayIndex)
  }
  return sorted
})

const categoryTotals = computed(() => {
  const totals = { attraction: 0, hotel: 0, meal: 0, transport: 0 }
  allItems.value.forEach((item) => {
    totals[item.type] = roundAmount(totals[item.type] + item.amount)
  })
  return {
    ...totals,
    total: roundAmount(totals.attraction + totals.hotel + totals.meal + totals.transport),
  }
})

const typeColor = (type: BudgetItemType): string =>
  CATEGORY_META.find((meta) => meta.type === type)?.color || '#ff8a3d'

const typeLabel = (type: BudgetItemType): string => t(`result.budget.${type}`)

// ============ 编辑价格 ============
const editingId = ref<string | null>(null)
const editingValue = ref('')
const editingInvalid = ref(false)
const editorRef = ref<HTMLInputElement | null>(null)

const startEdit = async (item: BudgetItem) => {
  editingId.value = item.id
  editingValue.value = String(roundAmount(item.amount))
  editingInvalid.value = false
  await nextTick()
  const input = Array.isArray(editorRef.value) ? editorRef.value[0] : editorRef.value
  input?.focus()
  input?.select()
}

const cancelEdit = () => {
  editingId.value = null
  editingValue.value = ''
  editingInvalid.value = false
}

const confirmEdit = (item: BudgetItem) => {
  if (editingId.value !== item.id) return
  const raw = editingValue.value.trim()
  const value = Number(raw)
  if (!raw || !Number.isFinite(value) || value < 0) {
    editingInvalid.value = true
    message.warning(t('result.budget.rangeInvalid'))
    return
  }
  const next = roundAmount(value)
  const day = props.plan.days[item.dayIndex]

  if (item.type === 'attraction' && day && item.sourceIndex !== undefined) {
    const attraction = day.attractions[item.sourceIndex]
    if (attraction) attraction.ticket_price = next
    recalculateBudgetTotals(props.plan)
  } else if (item.type === 'meal' && day && item.sourceIndex !== undefined) {
    const meal = day.meals[item.sourceIndex]
    if (meal) meal.estimated_cost = next
    recalculateBudgetTotals(props.plan)
  } else if (item.type === 'hotel' && day?.hotel) {
    day.hotel.estimated_cost = next
    recalculateBudgetTotals(props.plan)
  } else if (item.type === 'transport') {
    const prevTotal = toAmountNumber(props.plan.budget?.total_transportation)
    const nextTotal = Math.max(0, roundAmount(prevTotal - item.amount + next))
    recalculateBudgetTotals(props.plan, nextTotal)
  }

  cancelEdit()
  message.success(t('result.messages.budgetAmountUpdated'))
}

// ============ 移除与待选项 ============
interface PendingEntry {
  item: BudgetItem
  kind: 'attraction' | 'meal' | 'hotel'
  dayIndex: number
  index?: number
  attraction?: Attraction
  meal?: Meal
  hotel?: Hotel
}

const pending = ref<PendingEntry[]>([])

const showPendingPanel = computed(() => props.editMode || pending.value.length > 0)

const removeItem = (item: BudgetItem) => {
  const day = props.plan.days[item.dayIndex]
  if (!day) return
  if (item.type === 'attraction' && item.sourceIndex !== undefined) {
    const [attraction] = day.attractions.splice(item.sourceIndex, 1)
    if (attraction) pending.value.push({ item, kind: 'attraction', dayIndex: item.dayIndex, index: item.sourceIndex, attraction })
  } else if (item.type === 'meal' && item.sourceIndex !== undefined) {
    const [meal] = day.meals.splice(item.sourceIndex, 1)
    if (meal) pending.value.push({ item, kind: 'meal', dayIndex: item.dayIndex, index: item.sourceIndex, meal })
  } else if (item.type === 'hotel' && day.hotel) {
    const hotel = day.hotel
    day.hotel = null
    pending.value.push({ item, kind: 'hotel', dayIndex: item.dayIndex, hotel })
  } else {
    return
  }
  if (editingId.value === item.id) cancelEdit()
  recalculateBudgetTotals(props.plan)
  message.success(t('result.messages.budgetItemDeleted'))
}

const restorePending = (entry: PendingEntry) => {
  const day = props.plan.days[entry.dayIndex]
  if (!day) return
  if (entry.kind === 'attraction' && entry.attraction) {
    const at = Math.min(entry.index ?? day.attractions.length, day.attractions.length)
    day.attractions.splice(at, 0, entry.attraction)
  } else if (entry.kind === 'meal' && entry.meal) {
    const at = Math.min(entry.index ?? day.meals.length, day.meals.length)
    day.meals.splice(at, 0, entry.meal)
  } else if (entry.kind === 'hotel' && entry.hotel) {
    day.hotel = entry.hotel
  }
  pending.value = pending.value.filter((item) => item !== entry)
  recalculateBudgetTotals(props.plan)
  message.success(t('result.messages.budgetItemRestored'))
}

watch(
  () => props.editMode,
  (isEditing) => {
    if (!isEditing) {
      pending.value = []
      cancelEdit()
    }
  }
)
</script>

<style scoped>
.budget-toolbar :deep(.field-label) {
  margin: 0;
}
.budget-toolbar select.input {
  width: auto;
  min-width: 136px;
  padding-right: 28px;
}
.budget-layout.no-side {
  grid-template-columns: minmax(0, 1fr);
}
.price-editor input {
  width: 68px;
}
</style>
