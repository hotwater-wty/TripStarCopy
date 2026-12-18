// 单一 API 层：HTTP（axios）+ 任务事件流（WebSocket）
import axios, { AxiosError } from 'axios'
import { i18n } from '@/i18n'
import type {
  RuntimeSettingsUpdate,
  RuntimeSettingsView,
  TripChatRequest,
  TripChatResponse,
  TripFormData,
  TripHistoryItem,
  TripPlan,
  TripPlanResponse,
  TripPlanUpdateResponse,
  TripTaskCreated,
  TripTaskEvent,
  TripTaskStatusResponse,
} from '@/types'

const ENV_API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').trim().replace(/\/+$/, '')
const ENV_AMAP_WEB_JS_KEY = (import.meta.env.VITE_AMAP_WEB_JS_KEY ?? '').trim()

const STORAGE_API_BASE = 'tripstar.runtime.api_base_url'
const STORAGE_MAP_JS_KEY = 'tripstar.runtime.amap_web_js_key'
const STORAGE_GOOGLE_MAPS_KEY = 'tripstar.runtime.google_maps_api_key'
const STORAGE_USER_ID = 'tripstar.user_id'

const t = i18n.global.t

export class ApiError extends Error {
  status?: number
  constructor(message: string, status?: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

const normalizeUrl = (value: string | null | undefined): string =>
  String(value ?? '').trim().replace(/\/+$/, '')

// ============ 本地运行时项（只存浏览器） ============

export const getApiBaseUrl = (): string => {
  if (typeof window !== 'undefined') {
    const saved = normalizeUrl(window.localStorage.getItem(STORAGE_API_BASE))
    if (saved) return saved
  }
  if (ENV_API_BASE_URL) return ENV_API_BASE_URL
  if (typeof window !== 'undefined' && window.location) {
    return normalizeUrl(window.location.origin)
  }
  return 'http://localhost:8000'
}

export const setApiBaseUrl = (value: string): string => {
  const normalized = normalizeUrl(value) || normalizeUrl(ENV_API_BASE_URL) || normalizeUrl(window.location.origin)
  if (typeof window !== 'undefined') {
    if (normalized) window.localStorage.setItem(STORAGE_API_BASE, normalized)
    else window.localStorage.removeItem(STORAGE_API_BASE)
  }
  return normalized
}

export const getMapJsKey = (): string => {
  if (typeof window !== 'undefined') {
    const saved = String(window.localStorage.getItem(STORAGE_MAP_JS_KEY) ?? '').trim()
    if (saved) return saved
  }
  return ENV_AMAP_WEB_JS_KEY
}

export const getMapJsKeyHint = (): string => {
  const key = getMapJsKey()
  if (!key) return ''
  return key.length >= 8 ? key.slice(-4) : '••••'
}

export const setMapJsKey = (value: string): string => {
  const normalized = String(value ?? '').trim()
  if (typeof window !== 'undefined') {
    if (normalized) window.localStorage.setItem(STORAGE_MAP_JS_KEY, normalized)
    else window.localStorage.removeItem(STORAGE_MAP_JS_KEY)
  }
  return normalized
}

export const getGoogleMapsApiKey = (): string => {
  if (typeof window === 'undefined') return ''
  return String(window.localStorage.getItem(STORAGE_GOOGLE_MAPS_KEY) ?? '').trim()
}

export const setGoogleMapsApiKey = (value: string): void => {
  if (typeof window === 'undefined') return
  const normalized = String(value ?? '').trim()
  if (normalized) window.localStorage.setItem(STORAGE_GOOGLE_MAPS_KEY, normalized)
  else window.localStorage.removeItem(STORAGE_GOOGLE_MAPS_KEY)
}

export const getOrCreateUserId = (): string => {
  if (typeof window === 'undefined') return ''
  let uid = window.localStorage.getItem(STORAGE_USER_ID)
  if (!uid) {
    const cryptoObj = window.crypto as Crypto | undefined
    uid = cryptoObj && typeof cryptoObj.randomUUID === 'function'
      ? cryptoObj.randomUUID()
      : `${Date.now()}-${Math.random().toString(36).slice(2)}`
    window.localStorage.setItem(STORAGE_USER_ID, uid)
  }
  return uid
}

export const getPhotoUrl = (name: string, city?: string): string => {
  const params = new URLSearchParams({ name })
  if (city) params.set('city', city)
  return `${getApiBaseUrl()}/api/poi/image?${params.toString()}`
}

// ============ HTTP 客户端 ============

const http = axios.create({ timeout: 0 })

http.interceptors.request.use((config) => {
  config.baseURL = getApiBaseUrl()
  return config
})

const toApiError = (error: unknown, fallback: string): ApiError => {
  if (error instanceof ApiError) return error
  const axiosError = error as AxiosError<{ detail?: unknown; message?: string }>
  const status = axiosError?.response?.status
  const detail = axiosError?.response?.data?.detail
  if (typeof detail === 'string' && detail) return new ApiError(detail, status)
  if (Array.isArray(detail) && detail.length) {
    const first = detail[0] as { msg?: string }
    if (first?.msg) return new ApiError(first.msg, status)
  }
  if (axiosError?.message === 'Network Error' || !axiosError?.response) {
    return new ApiError(t('api.networkError'), status)
  }
  return new ApiError(axiosError?.message || fallback, status)
}

// ============ 行程任务 ============

export async function submitTripPlan(formData: TripFormData): Promise<TripTaskCreated> {
  try {
    const payload = { ...formData, user_id: formData.user_id || getOrCreateUserId() }
    const response = await http.post<TripTaskCreated>('/api/trip/plan', payload)
    return response.data
  } catch (error) {
    throw toApiError(error, t('api.submitTripPlanFailed'))
  }
}

export async function getTaskStatus(taskId: string): Promise<TripTaskStatusResponse> {
  try {
    const response = await http.get<TripTaskStatusResponse>(`/api/trip/status/${encodeURIComponent(taskId)}`)
    return response.data
  } catch (error) {
    throw toApiError(error, t('api.queryTaskStatusFailed'))
  }
}

export interface TaskSubscriptionHandlers {
  onEvent?: (event: TripTaskEvent) => void
}

/** 订阅任务 WebSocket 事件流；completed 时 resolve 结果为 TripPlanResponse，failed 时 reject。 */
export function subscribeTask(
  taskId: string,
  handlers?: TaskSubscriptionHandlers
): Promise<TripPlanResponse> {
  const wsBase = getApiBaseUrl().replace(/^http/i, 'ws')
  const wsUrl = `${wsBase}/api/trip/ws/${encodeURIComponent(taskId)}`

  return new Promise((resolve, reject) => {
    let settled = false
    const socket = new WebSocket(wsUrl)

    const settle = (fn: () => void) => {
      if (settled) return
      settled = true
      try { socket.close() } catch { /* ignore */ }
      fn()
    }

    socket.onmessage = (ev) => {
      try {
        const event = JSON.parse(ev.data) as TripTaskEvent
        handlers?.onEvent?.(event)
        if (event.status === 'completed') {
          if (!event.result) {
            settle(() => reject(new ApiError(t('api.generateTripPlanFailed'))))
            return
          }
          settle(() => resolve(event.result as TripPlanResponse))
          return
        }
        if (event.status === 'failed') {
          settle(() => reject(new ApiError(event.error || event.message || t('api.generateTripPlanFailed'))))
        }
      } catch (err) {
        settle(() => reject(toApiError(err, t('api.generateTripPlanFailed'))))
      }
    }

    socket.onerror = () => {
      settle(() => reject(new ApiError(t('api.taskStreamError'))))
    }

    socket.onclose = () => {
      if (!settled) {
        settle(() => reject(new ApiError(t('api.taskStreamClosed'))))
      }
    }
  })
}

export async function getTripHistory(limit = 8): Promise<TripHistoryItem[]> {
  try {
    const response = await http.get<{ items: TripHistoryItem[] }>('/api/trip/history', { params: { limit } })
    return Array.isArray(response.data?.items) ? response.data.items : []
  } catch (error) {
    throw toApiError(error, t('api.queryHistoryFailed'))
  }
}

export async function updateTripPlan(planId: string, plan: TripPlan): Promise<TripPlanUpdateResponse> {
  try {
    const response = await http.put<TripPlanUpdateResponse>(`/api/trip/${encodeURIComponent(planId)}`, { plan })
    return response.data
  } catch (error) {
    throw toApiError(error, t('api.saveTripPlanFailed'))
  }
}

export async function askTripChat(payload: TripChatRequest): Promise<TripChatResponse> {
  try {
    const response = await http.post<TripChatResponse>('/api/chat/ask', payload)
    return response.data
  } catch (error) {
    throw toApiError(error, t('api.chatFailed'))
  }
}

// ============ 运行时配置（后端脱敏视图） ============

export async function getRuntimeSettingsView(): Promise<RuntimeSettingsView> {
  try {
    const response = await http.get<{ success: boolean; data: RuntimeSettingsView }>('/api/settings')
    return response.data.data
  } catch (error) {
    throw toApiError(error, t('settings.messages.loadFailed'))
  }
}

export async function updateRuntimeSettings(
  updates: RuntimeSettingsUpdate
): Promise<RuntimeSettingsView> {
  try {
    const response = await http.put<{ success: boolean; data: RuntimeSettingsView }>('/api/settings', updates)
    return response.data.data
  } catch (error) {
    throw toApiError(error, t('settings.messages.saveFailed'))
  }
}
