<template>
  <header class="topbar">
    <router-link class="brand" to="/" :aria-label="`${t('app.name')} ${t('app.nameCn')}`">
      <svg class="brand-mark" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path d="M12 2.2l2.5 7.3 7.3 2.5-7.3 2.5L12 21.8l-2.5-7.3L2.2 12l7.3-2.5L12 2.2z" fill="currentColor" />
        <circle cx="12" cy="12" r="1.6" fill="#0b1117" />
      </svg>
      <span class="brand-name">{{ t('app.name') }}</span>
      <span class="brand-cn">{{ t('app.nameCn') }}</span>
    </router-link>
    <span v-if="context" class="topbar-context">{{ context }}</span>
    <div class="topbar-spacer"></div>
    <slot />
    <select
      class="pill-select"
      :value="locale"
      :aria-label="t('app.language.label')"
      @change="onLocaleChange"
    >
      <option value="zh-CN">{{ t('app.language.zh') }}</option>
      <option value="ja-JP">{{ t('app.language.ja') }}</option>
      <option value="en-US">{{ t('app.language.en') }}</option>
    </select>
    <a
      class="icon-btn"
      :href="GITHUB_URL"
      target="_blank"
      rel="noopener"
      :aria-label="t('topbar.github')"
      :title="t('topbar.github')"
    >
      <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2a10 10 0 0 0-3.16 19.49c.5.09.68-.22.68-.48v-1.7c-2.78.6-3.37-1.34-3.37-1.34-.45-1.16-1.11-1.47-1.11-1.47-.91-.62.07-.61.07-.61 1 .07 1.53 1.03 1.53 1.03.9 1.53 2.35 1.09 2.92.83.09-.65.35-1.09.63-1.34-2.22-.25-4.56-1.11-4.56-4.94 0-1.09.39-1.99 1.03-2.69-.1-.25-.45-1.27.1-2.65 0 0 .84-.27 2.75 1.03a9.56 9.56 0 0 1 5 0c1.91-1.3 2.75-1.03 2.75-1.03.55 1.38.2 2.4.1 2.65.64.7 1.03 1.6 1.03 2.69 0 3.84-2.34 4.68-4.57 4.93.36.31.68.92.68 1.85v2.75c0 .26.18.57.69.48A10 10 0 0 0 12 2z" /></svg>
    </a>
    <button
      class="icon-btn"
      type="button"
      :aria-label="t('topbar.settings')"
      :title="t('topbar.settings')"
      @click="emit('open-settings')"
    >
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3.2" /><path d="M19.4 15a1.7 1.7 0 0 0 .34 1.87l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.7 1.7 0 0 0-1.87-.34 1.7 1.7 0 0 0-1.04 1.56V21a2 2 0 1 1-4 0v-.09a1.7 1.7 0 0 0-1.11-1.56 1.7 1.7 0 0 0-1.87.34l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.7 1.7 0 0 0 .34-1.87 1.7 1.7 0 0 0-1.56-1.04H3a2 2 0 1 1 0-4h.09a1.7 1.7 0 0 0 1.56-1.11 1.7 1.7 0 0 0-.34-1.87l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.7 1.7 0 0 0 1.87.34h.09a1.7 1.7 0 0 0 1.02-1.56V3a2 2 0 1 1 4 0v.09a1.7 1.7 0 0 0 1.04 1.56 1.7 1.7 0 0 0 1.87-.34l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.7 1.7 0 0 0-.34 1.87v.09a1.7 1.7 0 0 0 1.56 1.02H21a2 2 0 1 1 0 4h-.09a1.7 1.7 0 0 0-1.51 1.04z" /></svg>
    </button>
  </header>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { setAppLocale, type AppLocale } from '@/i18n'

defineProps<{ context?: string }>()
const emit = defineEmits<{ 'open-settings': [] }>()

const { t, locale } = useI18n()
const GITHUB_URL = 'https://github.com/1sdv/TripStar'

const onLocaleChange = (event: Event) => {
  const value = (event.target as HTMLSelectElement).value as AppLocale
  setAppLocale(value)
}
</script>
