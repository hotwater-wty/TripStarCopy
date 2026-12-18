<template>
  <a-modal
    :open="open"
    :title="t('settings.title')"
    :width="660"
    :footer="null"
    :destroy-on-close="true"
    @cancel="close"
  >
    <div class="settings-form">
      <div v-if="loading" class="state-spinner" style="margin: 28px auto"></div>
      <template v-else>
        <!-- 本地浏览器设置 -->
        <div class="settings-group-title">{{ t('settings.groups.local') }}</div>
        <div class="settings-grid">
          <div class="settings-field is-wide">
            <label class="field-label" for="st-api-base">{{ t('settings.labels.apiBaseUrl') }}</label>
            <input
              id="st-api-base"
              v-model="form.apiBaseUrl"
              class="input"
              type="text"
              spellcheck="false"
              :placeholder="t('settings.placeholders.apiBaseUrl')"
            />
          </div>
          <div class="settings-field is-wide">
            <div class="field-top">
              <label class="field-label" for="st-map-js">{{ t('settings.labels.amapJsKey') }}</label>
              <span class="secret-state" :class="{ 'is-on': mapJsHint }">
                {{ mapJsHint ? t('settings.placeholders.secretConfigured', { hint: mapJsHint }) : t('settings.placeholders.secretEmpty') }}
              </span>
            </div>
            <input
              id="st-map-js"
              v-model="form.mapJsKey"
              class="input"
              type="password"
              autocomplete="off"
              :placeholder="t('settings.placeholders.amapJsKey')"
            />
          </div>
        </div>

        <!-- 地图服务 -->
        <div class="settings-group-title">{{ t('settings.groups.map') }}</div>
        <div class="settings-grid">
          <div class="settings-field is-wide">
            <div class="field-top">
              <label class="field-label" for="st-amap-web">{{ t('settings.labels.amapWebKey') }}</label>
              <span class="secret-state" :class="{ 'is-on': secretState('vite_amap_web_key').on }">{{ secretState('vite_amap_web_key').label }}</span>
            </div>
            <div style="display: flex; gap: 8px">
              <input
                id="st-amap-web"
                v-model="form.vite_amap_web_key"
                class="input"
                type="password"
                autocomplete="off"
                :placeholder="secretPlaceholder('vite_amap_web_key')"
                style="flex: 1"
              />
              <button
                v-if="view?.has_vite_amap_web_key"
                class="settings-clear-btn"
                type="button"
                :aria-pressed="clears.vite_amap_web_key"
                @click="clears.vite_amap_web_key = !clears.vite_amap_web_key"
              >
                {{ clears.vite_amap_web_key ? '↺' : t('settings.clear') }}
              </button>
            </div>
            <span class="field-hint">{{ t('settings.placeholders.amapWebKey') }}</span>
          </div>

          <div class="settings-field">
            <div class="field-top">
              <label class="field-label" for="st-google-key">{{ t('settings.labels.googleMapsApiKey') }}</label>
              <span class="secret-state" :class="{ 'is-on': secretState('google_maps_api_key').on }">{{ secretState('google_maps_api_key').label }}</span>
            </div>
            <input
              id="st-google-key"
              v-model="form.google_maps_api_key"
              class="input"
              type="password"
              autocomplete="off"
              :placeholder="secretPlaceholder('google_maps_api_key')"
            />
            <button
              v-if="view?.has_google_maps_api_key"
              class="settings-clear-btn"
              type="button"
              style="align-self: flex-start"
              :aria-pressed="clears.google_maps_api_key"
              @click="clears.google_maps_api_key = !clears.google_maps_api_key"
            >
              {{ clears.google_maps_api_key ? '↺' : t('settings.clear') }}
            </button>
          </div>
          <div class="settings-field">
            <label class="field-label" for="st-google-proxy">{{ t('settings.labels.googleMapsProxy') }}</label>
            <input
              id="st-google-proxy"
              v-model="form.google_maps_proxy"
              class="input"
              type="text"
              spellcheck="false"
              :placeholder="t('settings.placeholders.googleMapsProxy')"
            />
          </div>
        </div>

        <!-- 大模型服务 -->
        <div class="settings-group-title">{{ t('settings.groups.model') }}</div>
        <div class="settings-grid">
          <div class="settings-field">
            <label class="field-label" for="st-openai-url">{{ t('settings.labels.openaiBaseUrl') }}</label>
            <input
              id="st-openai-url"
              v-model="form.openai_base_url"
              class="input"
              type="text"
              spellcheck="false"
              :placeholder="t('settings.placeholders.openaiBaseUrl')"
            />
          </div>
          <div class="settings-field">
            <label class="field-label" for="st-openai-model">{{ t('settings.labels.openaiModel') }}</label>
            <input
              id="st-openai-model"
              v-model="form.openai_model"
              class="input"
              type="text"
              spellcheck="false"
              :placeholder="t('settings.placeholders.openaiModel')"
            />
          </div>
          <div class="settings-field is-wide">
            <div class="field-top">
              <label class="field-label" for="st-openai-key">{{ t('settings.labels.openaiApiKey') }}</label>
              <span class="secret-state" :class="{ 'is-on': secretState('openai_api_key').on }">{{ secretState('openai_api_key').label }}</span>
            </div>
            <div style="display: flex; gap: 8px">
              <input
                id="st-openai-key"
                v-model="form.openai_api_key"
                class="input"
                type="password"
                autocomplete="off"
                :placeholder="secretPlaceholder('openai_api_key')"
                style="flex: 1"
              />
              <button
                v-if="view?.has_openai_api_key"
                class="settings-clear-btn"
                type="button"
                :aria-pressed="clears.openai_api_key"
                @click="clears.openai_api_key = !clears.openai_api_key"
              >
                {{ clears.openai_api_key ? '↺' : t('settings.clear') }}
              </button>
            </div>
          </div>
        </div>

        <!-- 数据源 -->
        <div class="settings-group-title">{{ t('settings.groups.xhs') }}</div>
        <div class="settings-grid">
          <div class="settings-field is-wide">
            <div class="field-top">
              <label class="field-label" for="st-xhs-cookie">{{ t('settings.labels.xhsCookie') }}</label>
              <span class="secret-state" :class="{ 'is-on': secretState('xhs_cookie').on }">{{ secretState('xhs_cookie').label }}</span>
            </div>
            <textarea
              id="st-xhs-cookie"
              v-model="form.xhs_cookie"
              class="input"
              rows="2"
              spellcheck="false"
              :placeholder="secretPlaceholder('xhs_cookie')"
            ></textarea>
          </div>
        </div>
        <span class="field-hint">{{ t('settings.hints.secrets') }}</span>
      </template>
    </div>

    <div class="settings-footer">
      <span class="field-hint">{{ t('settings.hints.xhs') }}</span>
      <div class="sec-spacer"></div>
      <button class="btn btn-ghost" type="button" @click="close">{{ t('settings.cancel') }}</button>
      <button class="btn btn-primary" type="button" :disabled="saving || loading" @click="save">
        {{ saving ? t('settings.saving') : t('settings.save') }}
      </button>
    </div>
  </a-modal>
</template>

<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { message } from 'ant-design-vue'
import {
  getApiBaseUrl,
  getMapJsKeyHint,
  getRuntimeSettingsView,
  setApiBaseUrl,
  setGoogleMapsApiKey,
  setMapJsKey,
  updateRuntimeSettings,
} from '@/services/api'
import type { RuntimeSettingsUpdate, RuntimeSettingsView } from '@/types'

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{ 'update:open': [value: boolean]; saved: [] }>()

const { t } = useI18n()

const SECRET_KEYS = ['vite_amap_web_key', 'google_maps_api_key', 'xhs_cookie', 'openai_api_key'] as const
type SecretKey = (typeof SECRET_KEYS)[number]

const loading = ref(false)
const saving = ref(false)
const view = ref<RuntimeSettingsView | null>(null)
const mapJsHint = ref('')

const form = reactive({
  apiBaseUrl: '',
  mapJsKey: '',
  vite_amap_web_key: '',
  google_maps_api_key: '',
  google_maps_proxy: '',
  xhs_cookie: '',
  openai_base_url: '',
  openai_model: '',
  openai_api_key: '',
})

const clears = reactive<Record<SecretKey, boolean>>({
  vite_amap_web_key: false,
  google_maps_api_key: false,
  xhs_cookie: false,
  openai_api_key: false,
})

const close = () => emit('update:open', false)

const secretPlaceholder = (key: SecretKey): string => {
  const v = view.value
  const has = v ? v[`has_${key}` as keyof RuntimeSettingsView] : false
  if (has) {
    const hint = String(v?.[`${key}_hint` as keyof RuntimeSettingsView] ?? '')
    return t('settings.placeholders.secretConfigured', { hint })
  }
  return t('settings.placeholders.secretEmpty')
}

const secretState = (key: SecretKey): { on: boolean; label: string } => {
  const v = view.value
  const has = Boolean(v?.[`has_${key}` as keyof RuntimeSettingsView])
  if (!has) return { on: false, label: t('settings.notConfigured') }
  if (clears[key] && !form[key].trim()) return { on: false, label: t('settings.clear') }
  return { on: true, label: t('settings.configured') }
}

const loadView = async () => {
  loading.value = true
  try {
    const v = await getRuntimeSettingsView()
    view.value = v
    form.openai_base_url = v.openai_base_url || ''
    form.openai_model = v.openai_model || ''
    form.google_maps_proxy = v.google_maps_proxy || ''
    form.apiBaseUrl = getApiBaseUrl()
    form.mapJsKey = ''
    mapJsHint.value = getMapJsKeyHint()
    for (const key of SECRET_KEYS) {
      form[key] = ''
      clears[key] = false
    }
  } catch (error) {
    message.error((error as Error).message || t('settings.messages.loadFailed'))
    close()
  } finally {
    loading.value = false
  }
}

const save = async () => {
  if (saving.value || loading.value) return
  saving.value = true
  try {
    const updates: RuntimeSettingsUpdate = {}
    const v = view.value
    if (v) {
      if (form.google_maps_proxy.trim() !== (v.google_maps_proxy || '')) {
        updates.google_maps_proxy = form.google_maps_proxy.trim()
      }
      if (form.openai_base_url.trim() !== (v.openai_base_url || '')) {
        updates.openai_base_url = form.openai_base_url.trim()
      }
      if (form.openai_model.trim() !== (v.openai_model || '')) {
        updates.openai_model = form.openai_model.trim()
      }
    }
    for (const key of SECRET_KEYS) {
      const typed = form[key].trim()
      if (typed) updates[key] = typed
      else if (clears[key]) updates[key] = ''
    }

    if (Object.keys(updates).length > 0) {
      await updateRuntimeSettings(updates)
    }

    const currentBase = getApiBaseUrl()
    const nextBase = form.apiBaseUrl.trim().replace(/\/+$/, '')
    if (nextBase && nextBase !== currentBase) setApiBaseUrl(nextBase)
    if (form.mapJsKey.trim()) setMapJsKey(form.mapJsKey.trim())
    if (updates.google_maps_api_key !== undefined) setGoogleMapsApiKey(updates.google_maps_api_key)

    message.success(t('settings.messages.saved'))
    emit('saved')
    emit('update:open', false)
  } catch (error) {
    message.error((error as Error).message || t('settings.messages.saveFailed'))
  } finally {
    saving.value = false
  }
}

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) void loadView()
  }
)
</script>
