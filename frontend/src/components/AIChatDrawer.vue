<template>
  <Teleport to="body">
    <div class="drawer-backdrop" :class="{ 'is-open': open }" @click="close"></div>
    <aside
      class="drawer"
      :class="{ 'is-open': open }"
      role="dialog"
      aria-modal="true"
      :aria-hidden="!open"
      :inert="!open"
      :aria-label="t('result.chat.title')"
      @keydown.esc="close"
    >
      <div class="drawer-head">
        <div class="drawer-title">
          {{ t('result.chat.title') }}
          <small>{{ t('result.chat.subtitle', { context: contextText }) }}</small>
        </div>
        <button ref="closeBtnRef" class="icon-btn" type="button" :aria-label="t('result.chat.close')" @click="close">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg>
        </button>
      </div>

      <div ref="bodyRef" class="drawer-body">
        <div class="msg msg-ai">{{ t('result.chat.welcome') }}</div>
        <div class="quick-list">
          <button class="quick" type="button" :disabled="loading" @click="send(quickPrice)">{{ quickPrice }}</button>
          <button class="quick" type="button" :disabled="loading" @click="send(quickSuitability)">{{ quickSuitability }}</button>
          <button class="quick" type="button" :disabled="loading" @click="send(quickMeal)">{{ quickMeal }}</button>
        </div>
        <div
          v-for="(msg, index) in conversation"
          :key="index"
          class="msg"
          :class="msg.role === 'user' ? 'msg-user' : 'msg-ai'"
        >{{ msg.content }}</div>
        <div v-if="loading" class="msg msg-ai msg-loading" :aria-label="t('result.chat.thinking')">
          <i></i><i></i><i></i>
        </div>
        <div v-if="errorText" class="drawer-error" role="alert">{{ errorText }}</div>
      </div>

      <div class="drawer-foot">
        <textarea
          ref="inputRef"
          v-model="input"
          class="input chat-input"
          rows="1"
          :placeholder="t('result.chat.placeholder')"
          :aria-label="t('result.chat.placeholder')"
          @keydown.enter.exact.prevent="send()"
        ></textarea>
        <button class="btn btn-primary" type="button" :disabled="loading || !input.trim()" @click="send()">
          {{ t('result.chat.send') }}
        </button>
      </div>
    </aside>
  </Teleport>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { askTripChat } from '@/services/api'
import type { ChatMessage, TripPlan } from '@/types'

const props = defineProps<{
  open: boolean
  plan: TripPlan
}>()
const emit = defineEmits<{ 'update:open': [value: boolean] }>()

const { t } = useI18n()

const input = ref('')
const loading = ref(false)
const errorText = ref('')
const conversation = ref<ChatMessage[]>([])
const bodyRef = ref<HTMLElement | null>(null)
const inputRef = ref<HTMLTextAreaElement | null>(null)
const closeBtnRef = ref<HTMLButtonElement | null>(null)
let lastFocused: HTMLElement | null = null

const quickPrice = computed(() => t('result.chat.quickPrice'))
const quickSuitability = computed(() => t('result.chat.quickSuitability'))
const quickMeal = computed(() => t('result.chat.quickMeal'))

const contextText = computed(() => {
  const city = props.plan?.city || (props.plan?.cities || [])[0] || ''
  const days = props.plan?.days?.length || 0
  if (!city) return t('result.chat.contextFallback')
  return `${city} ${t('common.dayCount', { count: days })}`
})

const scrollToBottom = async () => {
  await nextTick()
  if (bodyRef.value) bodyRef.value.scrollTop = bodyRef.value.scrollHeight
}

const send = async (preset?: string) => {
  const content = (preset ?? input.value).trim()
  if (!content || loading.value) return

  const history = conversation.value.map((m) => ({ ...m }))
  conversation.value.push({ role: 'user', content })
  input.value = ''
  loading.value = true
  errorText.value = ''
  void scrollToBottom()

  try {
    const response = await askTripChat({
      message: content,
      trip_plan: JSON.parse(JSON.stringify(props.plan)) as Record<string, unknown>,
      history,
    })
    conversation.value.push({ role: 'assistant', content: response.reply || t('result.chat.error') })
  } catch (error) {
    errorText.value = (error as Error).message || t('result.chat.error')
  } finally {
    loading.value = false
    void scrollToBottom()
  }
}

const close = () => emit('update:open', false)

watch(
  () => props.open,
  async (isOpen) => {
    if (isOpen) {
      lastFocused = document.activeElement instanceof HTMLElement ? document.activeElement : null
      await nextTick()
      inputRef.value?.focus()
    } else if (lastFocused) {
      lastFocused.focus()
      lastFocused = null
    }
  }
)
</script>
