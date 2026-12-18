<template>
  <section class="result-section" aria-labelledby="map-title">
    <div class="page-head">
      <div>
        <h1 id="map-title" class="page-title">{{ t('result.map.title') }}</h1>
        <p class="page-sub">{{ t('result.map.meta', { n: stops.length }) }}</p>
      </div>
      <button class="btn btn-ghost btn-sm" type="button" @click="renderMap">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 11a8 8 0 1 0-2.3 6" /><path d="M20 4v7h-7" /></svg>
        {{ t('result.map.refresh') }}
      </button>
    </div>

    <div class="map-card">
      <div class="map-viewport">
        <div ref="containerRef" class="map-container"></div>
        <div v-if="loading" class="map-loading" role="status" aria-live="polite">
          <span class="spinner"></span>
          {{ t('result.map.loading') }}
        </div>
        <div v-if="errorText" class="map-error" role="alert">
          <span>{{ errorText }}</span>
          <div style="display: flex; gap: 8px">
            <button v-if="needsKey" class="btn btn-ghost btn-sm" type="button" @click="emit('open-settings')">
              {{ t('topbar.settings') }}
            </button>
            <button v-else class="btn btn-ghost btn-sm" type="button" @click="renderMap">
              {{ t('result.map.retry') }}
            </button>
          </div>
        </div>
        <div v-if="provider && !errorText" class="map-legend">
          <span class="lg"><i style="background: #ff8a3d"></i>{{ t('result.map.legendRouteDrive') }}</span>
          <span class="lg"><i style="background: #5cc8ae"></i>{{ t('result.map.legendRouteWalk') }}</span>
          <span class="lg"><i class="is-dashed" style="color: #7bc0e8"></i>{{ t('result.map.legendRouteStraight') }}</span>
          <span class="lg" style="opacity: 0.65">{{ provider === 'google' ? '© Google Maps' : '© 高德地图' }}</span>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import AMapLoader from '@amap/amap-jsapi-loader'
import { Loader as GoogleMapsLoader } from '@googlemaps/js-api-loader'
import { getGoogleMapsApiKey, getMapJsKey } from '@/services/api'
import { formatAmount, localeTagOf, toAmountNumber } from '@/utils/format'
import type { TripPlan } from '@/types'

const props = defineProps<{ plan: TripPlan }>()
const emit = defineEmits<{ 'open-settings': [] }>()

const { t, locale } = useI18n()
const tag = computed(() => localeTagOf(String(locale.value)))

const AMAP_CONTAINER_ID = 'ts-amap-container'
const GOOGLE_CONTAINER_ID = 'google-map-container'
const DEFAULT_CENTER: [number, number] = [116.397128, 39.916527]
const DAY_COLORS = ['#ff8a3d', '#5cc8ae', '#7bc0e8', '#ffb25e', '#f0705c', '#c792ea', '#8bd17c', '#e5989b']

type RouteMode = 'driving' | 'walking'

interface MapStop {
  dayIndex: number
  stopIndex: number
  name: string
  address: string
  duration: number
  ticket: number
  lng: number
  lat: number
  color: string
}

interface DayChain {
  dayIndex: number
  transportation: string
  stops: MapStop[]
}

const escapeHtml = (value: unknown): string =>
  String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')

const detectRouteMode = (transportation: string): RouteMode => {
  const normalized = String(transportation || '').toLowerCase()
  if (/(步行|徒步|散步|walk|walking)/i.test(normalized)) return 'walking'
  return 'driving'
}

const chains = computed<DayChain[]>(() => {
  const result: DayChain[] = []
  const days = props.plan?.days || []
  days.forEach((day, dayIndex) => {
    const color = DAY_COLORS[dayIndex % DAY_COLORS.length]
    const stops: MapStop[] = []
    ;(day.attractions || []).forEach((attraction, attrIndex) => {
      const lng = Number(attraction.location?.longitude)
      const lat = Number(attraction.location?.latitude)
      if (!Number.isFinite(lng) || !Number.isFinite(lat) || (lng === 0 && lat === 0)) return
      stops.push({
        dayIndex,
        stopIndex: attrIndex,
        name: attraction.name,
        address: attraction.address || '',
        duration: Number(attraction.visit_duration) || 0,
        ticket: toAmountNumber(attraction.ticket_price),
        lng,
        lat,
        color,
      })
    })
    result.push({ dayIndex, transportation: day.transportation || '', stops })
  })
  return result
})

const stops = computed<MapStop[]>(() => chains.value.flatMap((chain) => chain.stops))

const loading = ref(false)
const errorText = ref('')
const needsKey = ref(false)
const provider = ref<'amap' | 'google' | ''>('')
const containerRef = ref<HTMLElement | null>(null)

// ============ 生命周期管理 ============
let mapGeneration = 0
let amapInstance: any = null
let googleMap: google.maps.Map | null = null
let googleOverlays: Array<{ setMap: (map: google.maps.Map | null) => void }> = []

const destroyMaps = () => {
  if (amapInstance) {
    try { amapInstance.destroy() } catch { /* ignore */ }
    amapInstance = null
  }
  if (googleMap) {
    try { google.maps.event.clearInstanceListeners(googleMap) } catch { /* ignore */ }
    googleMap = null
  }
  googleOverlays.forEach((overlay) => {
    try { overlay.setMap(null) } catch { /* ignore */ }
  })
  googleOverlays = []
  if (containerRef.value) containerRef.value.innerHTML = ''
  provider.value = ''
}

const withTimeout = <T,>(promise: Promise<T>, ms: number): Promise<T> =>
  new Promise<T>((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('timeout')), ms)
    promise.then(
      (value) => { clearTimeout(timer); resolve(value) },
      (error) => { clearTimeout(timer); reject(error) }
    )
  })

// ============ 弹窗内容 ============
const buildInfoContent = (stop: MapStop, cls: 'ts-map-info' | 'ts-gmap-info'): string => {
  const dayStop = t('result.map.infoDayStop', { day: stop.dayIndex + 1, stop: stop.stopIndex + 1 })
  const duration = t('result.days.stayLabel', { min: stop.duration })
  const ticket = stop.ticket > 0 ? `¥${formatAmount(stop.ticket)}` : t('result.days.free')
  const detail = `${duration} · ${t('result.days.ticket')} ${ticket}`
  if (cls === 'ts-map-info') {
    return `
      <div class="ts-map-info">
        <div class="l sub">${escapeHtml(dayStop)}</div>
        <div class="t">${escapeHtml(stop.name)}</div>
        ${stop.address ? `<div class="l">${escapeHtml(stop.address)}</div>` : ''}
        <div class="l">${escapeHtml(detail)}</div>
      </div>`
  }
  return `
    <div class="ts-gmap-info">
      <div class="t">${escapeHtml(stop.name)}</div>
      <div class="l">${escapeHtml(dayStop)}</div>
      ${stop.address ? `<div class="l">${escapeHtml(stop.address)}</div>` : ''}
      <div class="l">${escapeHtml(detail)}</div>
    </div>`
}

// ============ 高德地图 ============
const searchAmapRoute = (
  AMap: any,
  mode: RouteMode,
  start: [number, number],
  end: [number, number]
): Promise<Array<[number, number]> | null> =>
  new Promise((resolve) => {
    try {
      const Ctor = mode === 'walking' ? AMap.Walking : AMap.Driving
      if (typeof Ctor !== 'function') {
        resolve(null)
        return
      }
      const options: Record<string, unknown> = {}
      if (mode === 'driving' && AMap.DrivingPolicy) options.policy = AMap.DrivingPolicy.LEAST_TIME
      const service = new Ctor(options)
      const origin = new AMap.LngLat(start[0], start[1])
      const destination = new AMap.LngLat(end[0], end[1])
      const timer = setTimeout(() => resolve(null), 4500)
      service.search(origin, destination, (status: string, result: any) => {
        clearTimeout(timer)
        if (status === 'complete' && result?.routes?.length) {
          const path: Array<[number, number]> = []
          result.routes[0].steps?.forEach((step: any) => {
            step.path?.forEach((point: any) => path.push([Number(point.lng), Number(point.lat)]))
          })
          resolve(path.length >= 2 ? path : null)
        } else {
          resolve(null)
        }
      })
    } catch {
      resolve(null)
    }
  })

const initAmap = async (key: string, generation: number, allStops: MapStop[], dayChains: DayChain[]) => {
  const container = containerRef.value
  if (!container) throw new Error('map container missing')

  const AMap: any = await AMapLoader.load({
    key,
    version: '2.0',
    plugins: ['AMap.Marker', 'AMap.Polyline', 'AMap.InfoWindow', 'AMap.Driving', 'AMap.Walking'],
  })
  if (generation !== mapGeneration) return

  container.innerHTML = ''
  const el = document.createElement('div')
  el.id = AMAP_CONTAINER_ID
  el.style.width = '100%'
  el.style.height = '100%'
  container.appendChild(el)

  const map = new AMap.Map(el, {
    zoom: 12,
    center: DEFAULT_CENTER,
    viewMode: '3D',
    mapStyle: 'amap://styles/darkblue',
    resizeEnable: true,
    WebGLParams: { preserveDrawingBuffer: true },
  })
  amapInstance = map
  provider.value = 'amap'

  const overlays: any[] = []
  let infoWindow: any = null

  allStops.forEach((stop) => {
    const marker = new AMap.Marker({
      position: [stop.lng, stop.lat],
      anchor: 'center',
      zIndex: 130 + stop.dayIndex * 10 + stop.stopIndex,
      content: `<div class="ts-map-marker"><span class="ts-map-marker__badge" style="--marker-color:${stop.color}">${stop.dayIndex + 1}-${stop.stopIndex + 1}</span></div>`,
    })
    marker.on('click', () => {
      try {
        if (infoWindow) infoWindow.close()
        infoWindow = new AMap.InfoWindow({
          isCustom: true,
          content: buildInfoContent(stop, 'ts-map-info'),
          offset: new AMap.Pixel(0, -18),
        })
        infoWindow.open(map, [stop.lng, stop.lat])
      } catch { /* ignore */ }
    })
    map.add(marker)
    overlays.push(marker)
  })

  if (overlays.length) {
    try { map.setFitView(overlays, false, [70, 70, 70, 70]) } catch { /* ignore */ }
  }

  dayChains.forEach((chain) => {
    if (chain.stops.length < 2) return
    const mode = detectRouteMode(chain.transportation)
    for (let i = 0; i < chain.stops.length - 1; i += 1) {
      const from = chain.stops[i]
      const to = chain.stops[i + 1]
      const start: [number, number] = [from.lng, from.lat]
      const end: [number, number] = [to.lng, to.lat]
      void searchAmapRoute(AMap, mode, start, end).then((path) => {
        if (generation !== mapGeneration || amapInstance !== map) return
        const routed = Boolean(path && path.length >= 2)
        try {
          const polyline = routed
            ? new AMap.Polyline({
                path,
                strokeColor: mode === 'walking' ? '#5cc8ae' : '#ff8a3d',
                strokeWeight: mode === 'walking' ? 4 : 4.5,
                strokeOpacity: 0.9,
                strokeStyle: mode === 'walking' ? 'dashed' : 'solid',
                strokeDasharray: [10, 8],
                showDir: true,
                zIndex: 80,
                lineJoin: 'round',
                lineCap: 'round',
              })
            : new AMap.Polyline({
                path: [start, end],
                strokeColor: '#7bc0e8',
                strokeWeight: 2.5,
                strokeOpacity: 0.85,
                strokeStyle: 'dashed',
                strokeDasharray: [8, 8],
                zIndex: 70,
              })
          map.add(polyline)
          overlays.push(polyline)
        } catch { /* ignore */ }
      })
    }
  })
}

// ============ Google Maps ============
const GOOGLE_DARK_STYLE: google.maps.MapTypeStyle[] = [
  { elementType: 'geometry', stylers: [{ color: '#242f3e' }] },
  { elementType: 'labels.text.stroke', stylers: [{ color: '#242f3e' }] },
  { elementType: 'labels.text.fill', stylers: [{ color: '#746855' }] },
  { featureType: 'administrative.locality', elementType: 'labels.text.fill', stylers: [{ color: '#d59563' }] },
  { featureType: 'poi', elementType: 'labels.text.fill', stylers: [{ color: '#d59563' }] },
  { featureType: 'poi.park', elementType: 'geometry', stylers: [{ color: '#263c3f' }] },
  { featureType: 'poi.park', elementType: 'labels.text.fill', stylers: [{ color: '#6b9a76' }] },
  { featureType: 'road', elementType: 'geometry', stylers: [{ color: '#38414e' }] },
  { featureType: 'road', elementType: 'geometry.stroke', stylers: [{ color: '#212a37' }] },
  { featureType: 'road', elementType: 'labels.text.fill', stylers: [{ color: '#9ca5b3' }] },
  { featureType: 'road.highway', elementType: 'geometry', stylers: [{ color: '#746855' }] },
  { featureType: 'road.highway', elementType: 'geometry.stroke', stylers: [{ color: '#1f2835' }] },
  { featureType: 'road.highway', elementType: 'labels.text.fill', stylers: [{ color: '#f3d19c' }] },
  { featureType: 'transit', elementType: 'geometry', stylers: [{ color: '#2f3948' }] },
  { featureType: 'transit.station', elementType: 'labels.text.fill', stylers: [{ color: '#d59563' }] },
  { featureType: 'water', elementType: 'geometry', stylers: [{ color: '#17263c' }] },
  { featureType: 'water', elementType: 'labels.text.fill', stylers: [{ color: '#515c6d' }] },
  { featureType: 'water', elementType: 'labels.text.stroke', stylers: [{ color: '#17263c' }] },
]

const buildGooglePin = (stop: MapStop): string => {
  const text = `${stop.dayIndex + 1}-${stop.stopIndex + 1}`
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="34" height="42" viewBox="0 0 34 42"><path d="M17 0C7.6 0 0 7.6 0 17C0 29.8 17 42 17 42C17 42 34 29.8 34 17C34 7.6 26.4 0 17 0Z" fill="${stop.color}" stroke="#0b1117" stroke-width="2"/><text x="17" y="22" font-family="sans-serif" font-size="12" font-weight="700" fill="#1b1208" text-anchor="middle">${text}</text></svg>`
  return `data:image/svg+xml;charset=UTF-8,${encodeURIComponent(svg)}`
}

const initGoogle = async (apiKey: string, generation: number, allStops: MapStop[], dayChains: DayChain[]) => {
  const container = containerRef.value
  if (!container) throw new Error('map container missing')

  const loader = new GoogleMapsLoader({ apiKey, version: 'weekly', language: tag.value })
  const googleApi = await loader.importLibrary('maps')
  if (generation !== mapGeneration) return
  const routesApi = await loader.importLibrary('routes')
  if (generation !== mapGeneration) return
  const { Map } = googleApi as google.maps.MapsLibrary

  container.innerHTML = ''
  const el = document.createElement('div')
  el.id = GOOGLE_CONTAINER_ID
  el.style.width = '100%'
  el.style.height = '100%'
  container.appendChild(el)

  const map = new Map(el, {
    center: { lat: DEFAULT_CENTER[1], lng: DEFAULT_CENTER[0] },
    zoom: 12,
    mapTypeId: 'roadmap',
    disableDefaultUI: true,
    zoomControl: true,
    styles: GOOGLE_DARK_STYLE,
  })
  googleMap = map
  provider.value = 'google'

  const bounds = new google.maps.LatLngBounds()
  allStops.forEach((stop) => {
    const position = { lat: stop.lat, lng: stop.lng }
    bounds.extend(position)
    const marker = new google.maps.Marker({
      position,
      map,
      icon: { url: buildGooglePin(stop), scaledSize: new google.maps.Size(34, 42), anchor: new google.maps.Point(17, 42) },
      title: stop.name,
      zIndex: 130 + stop.dayIndex * 10 + stop.stopIndex,
    })
    const infoWindow = new google.maps.InfoWindow({ content: buildInfoContent(stop, 'ts-gmap-info') })
    marker.addListener('click', () => {
      infoWindow.open({ map, anchor: marker })
    })
    googleOverlays.push(marker)
  })

  if (!bounds.isEmpty()) {
    if (allStops.length === 1) {
      map.setCenter(bounds.getCenter())
      map.setZoom(15)
    } else {
      map.fitBounds(bounds, 64)
    }
  }

  const directionsService = new google.maps.DirectionsService()
  const { DirectionsRenderer, DirectionsService, TravelMode, Polyline, SymbolPath } = googleApi as unknown as {
    DirectionsRenderer: typeof google.maps.DirectionsRenderer
    DirectionsService: typeof google.maps.DirectionsService
    TravelMode: typeof google.maps.TravelMode
    Polyline: typeof google.maps.Polyline
    SymbolPath: typeof google.maps.SymbolPath
  }
  void routesApi
  void directionsService

  const service = new DirectionsService()
  dayChains.forEach((chain) => {
    if (chain.stops.length < 2) return
    const mode = detectRouteMode(chain.transportation)
    const travelMode = mode === 'walking' ? TravelMode.WALKING : TravelMode.DRIVING
    for (let i = 0; i < chain.stops.length - 1; i += 1) {
      const from = chain.stops[i]
      const to = chain.stops[i + 1]
      const origin = { lat: from.lat, lng: from.lng }
      const destination = { lat: to.lat, lng: to.lng }
      const straight = new Polyline({
        path: [origin, destination],
        map,
        strokeOpacity: 0,
        zIndex: 1,
        icons: [{
          icon: { path: SymbolPath.CIRCLE, scale: 2, fillColor: '#7bc0e8', fillOpacity: 0.9, strokeOpacity: 0 },
          offset: '0',
          repeat: '14px',
        }],
      })
      googleOverlays.push(straight)

      service.route({ origin, destination, travelMode }, (result, status) => {
        if (generation !== mapGeneration || googleMap !== map) return
        if (status === 'OK' && result) {
          straight.setMap(null)
          const renderer = new DirectionsRenderer({
            map,
            suppressMarkers: true,
            preserveViewport: true,
            polylineOptions: {
              strokeColor: mode === 'walking' ? '#5cc8ae' : '#ff8a3d',
              strokeWeight: mode === 'walking' ? 4 : 4.5,
              strokeOpacity: 0.9,
              zIndex: 2,
            },
          })
          renderer.setDirections(result)
          googleOverlays.push(renderer)
        }
      })
    }
  })
}

// ============ 主入口 ============
const renderMap = async () => {
  if (!containerRef.value) return
  const generation = ++mapGeneration
  destroyMaps()
  errorText.value = ''
  needsKey.value = false
  loading.value = true

  const allStops = stops.value
  const dayChains = chains.value
  const googleKey = getGoogleMapsApiKey()

  if (googleKey) {
    try {
      await withTimeout(initGoogle(googleKey, generation, allStops, dayChains), 6000)
      if (generation === mapGeneration) loading.value = false
      return
    } catch (error) {
      if (generation !== mapGeneration) return
      console.warn('Google Maps 加载失败，降级高德地图:', error)
      destroyMaps()
      // 使超时后仍在进行的 Google 初始化失效
      mapGeneration += 1
    }
  }

  const amapKey = getMapJsKey()
  if (!amapKey) {
    needsKey.value = true
    errorText.value = t('result.map.noKey')
    loading.value = false
    return
  }

  const amapGeneration = ++mapGeneration
  try {
    await initAmap(amapKey, amapGeneration, allStops, dayChains)
  } catch (error) {
    if (amapGeneration !== mapGeneration) return
    console.error('AMap 初始化失败:', error)
    errorText.value = `${t('result.map.failed')} · ${(error as Error).message || ''}`
  } finally {
    if (amapGeneration === mapGeneration) loading.value = false
  }
}

watch(
  () => props.plan,
  async () => {
    await nextTick()
    void renderMap()
  }
)

onMounted(() => {
  void nextTick(() => renderMap())
})

onBeforeUnmount(() => {
  mapGeneration += 1
  destroyMaps()
})
</script>
