<template>
  <section class="result-section" aria-labelledby="graph-title">
    <div class="page-head">
      <div>
        <h1 id="graph-title" class="page-title">{{ t('result.graph.title') }}</h1>
        <p class="page-sub">{{ t('result.graph.meta', { nodes: nodes.length, edges: edges.length }) }}</p>
      </div>
    </div>

    <div class="graph-card">
      <div class="graph-toolbar">
        <button
          v-for="(cat, index) in categories"
          :key="index"
          class="graph-legend-item"
          :class="{ 'is-off': isOff(index) }"
          type="button"
          :aria-pressed="!isOff(index)"
          :disabled="categories.length <= 1 || (!isOff(index) && enabledCount <= 1)"
          @click="toggleCategory(index)"
        >
          <i :style="{ background: colorForCategory(index) }"></i>{{ cat.name }}
        </button>
        <div class="sec-spacer"></div>
        <button class="btn btn-ghost btn-sm" type="button" :disabled="!nodes.length" @click="resetView">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 11a8 8 0 1 0-2.3 6" /><path d="M20 4v7h-7" /></svg>
          {{ t('result.graph.reset') }}
        </button>
      </div>
      <div v-if="!nodes.length" class="graph-empty">{{ t('result.graph.empty') }}</div>
      <div v-show="visible.nodes.length" ref="canvasRef" class="graph-canvas"></div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import * as echarts from 'echarts'
import type { GraphEdge, GraphNode, KnowledgeGraphData } from '@/types'

const props = defineProps<{ graph: KnowledgeGraphData | null }>()

const { t, locale } = useI18n()

const PALETTE = ['#ff8a3d', '#5cc8ae', '#7bc0e8', '#ffb25e', '#f0705c', '#c792ea', '#8bd17c', '#e5989b']

const emptyGraph: KnowledgeGraphData = { nodes: [], edges: [], categories: [] }
const graph = computed<KnowledgeGraphData>(() => props.graph || emptyGraph)
const nodes = computed<GraphNode[]>(() => graph.value.nodes || [])
const edges = computed<GraphEdge[]>(() => graph.value.edges || [])
const categories = computed(() => graph.value.categories || [])

const colorForCategory = (index: number): string => PALETTE[index % PALETTE.length]

// ============ 分类筛选 ============
const disabled = ref<number[]>([])
const isOff = (index: number): boolean => disabled.value.includes(index)
const enabledCount = computed(() => categories.value.length - disabled.value.filter((i) => i < categories.value.length).length)

const toggleCategory = (index: number) => {
  if (disabled.value.includes(index)) {
    disabled.value = disabled.value.filter((i) => i !== index)
  } else if (enabledCount.value > 1) {
    disabled.value = [...disabled.value, index]
  }
}

watch(
  () => props.graph,
  () => {
    disabled.value = []
  }
)

const visible = computed(() => {
  const off = new Set(disabled.value)
  const allowed = nodes.value.filter((node) => !off.has(Number(node.category) || 0))
  const ids = new Set(allowed.map((node) => String(node.id)))
  const links = edges.value.filter((edge) => ids.has(String(edge.source)) && ids.has(String(edge.target)))
  return { nodes: allowed, edges: links }
})

// ============ 颜色与尺寸 ============
const parseHex = (hex: string): [number, number, number] => {
  const clean = hex.replace('#', '')
  const full = clean.length === 3 ? clean.split('').map((c) => c + c).join('') : clean
  const num = parseInt(full, 16)
  if (Number.isNaN(num)) return [255, 138, 61]
  return [(num >> 16) & 255, (num >> 8) & 255, num & 255]
}

const lighten = (hex: string, amount: number): string => {
  const [r, g, b] = parseHex(hex)
  const mix = (channel: number) => Math.round(channel + (255 - channel) * amount)
  return `rgb(${mix(r)}, ${mix(g)}, ${mix(b)})`
}

const hexToRgba = (hex: string, alpha: number): string => {
  const [r, g, b] = parseHex(hex)
  return `rgba(${r}, ${g}, ${b}, ${alpha})`
}

const nodeSize = (node: GraphNode): number => {
  const raw = Number(node.symbolSize) || 30
  return Math.max(18, Math.min(58, Math.round(raw * 0.85)))
}

const truncate = (text: string, max: number): string => {
  const chars = Array.from(String(text || ''))
  return chars.length > max ? `${chars.slice(0, max).join('')}…` : chars.join('')
}

const escapeHtml = (value: unknown): string =>
  String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')

// ============ ECharts ============
let chart: echarts.ECharts | null = null
const canvasRef = ref<HTMLElement | null>(null)

const buildOption = (width: number, height: number): echarts.EChartsOption => {
  const cats = categories.value
  const current = visible.value
  const count = Math.max(1, current.nodes.length)
  const repulsion = Math.min(650, Math.max(180, count * 9))
  const edgeLength: [number, number] = count > 60 ? [38, 110] : [46, 140]
  const centerX = width / 2
  const centerY = height / 2
  const outerRadius = Math.min(width, height) * 0.32
  const innerRadius = outerRadius * 0.42

  // 按“核心节点在内圈、其余节点在外圈”的初始位置，避免力导向把节点甩出可视区
  const isCore = (node: GraphNode): boolean => (Number(node.symbolSize) || 0) >= 42
  const ringNodes = current.nodes.filter((node) => !isCore(node))
  const coreNodes = current.nodes.filter((node) => isCore(node))
  const positionOf = new Map<string, { x: number; y: number }>()
  const placeRing = (list: GraphNode[], radius: number, offset: number) => {
    list.forEach((node, i) => {
      const angle = (i / Math.max(1, list.length)) * Math.PI * 2 + offset
      positionOf.set(String(node.id), {
        x: centerX + Math.cos(angle) * radius,
        y: centerY + Math.sin(angle) * radius,
      })
    })
  }
  placeRing(coreNodes, innerRadius, -Math.PI / 2)
  placeRing(ringNodes, outerRadius, 0)

  const data = current.nodes.map((node) => {
    const catIndex = Number(node.category) || 0
    const base = colorForCategory(catIndex)
    const size = nodeSize(node)
    const labelText = truncate(node.name, 8)
    const pos = positionOf.get(String(node.id)) || { x: centerX, y: centerY }
    return {
      id: String(node.id),
      name: node.name,
      category: catIndex,
      value: node.value ?? '',
      x: pos.x,
      y: pos.y,
      symbol: 'circle',
      symbolSize: size,
      itemStyle: {
        color: new echarts.graphic.RadialGradient(0.35, 0.32, 1, [
          { offset: 0, color: lighten(base, 0.5) },
          { offset: 1, color: base },
        ]),
        shadowBlur: 12,
        shadowColor: hexToRgba(base, 0.32),
        borderColor: 'rgba(242, 236, 222, 0.3)',
        borderWidth: 1,
      },
      label: {
        show: size >= 26,
        position: 'bottom' as const,
        distance: 4,
        formatter: labelText,
        color: '#f2ecde',
        fontSize: 11,
        fontWeight: 500 as const,
        textBorderColor: 'rgba(11, 17, 23, 0.85)',
        textBorderWidth: 2,
      },
    }
  })

  const links = current.edges.map((edge) => ({
    source: String(edge.source),
    target: String(edge.target),
    relation: edge.label || '',
    lineStyle: { curveness: 0.12 },
  }))

  const tooltipFormatter = (params: any): string => {
    if (params.dataType === 'edge') {
      const raw = params.data?.relation || ''
      return `<span style="color:#ffb25e">${escapeHtml(raw || t('result.graph.relation'))}</span>`
    }
    const node = params.data || {}
    const catName = cats[Number(node.category)]?.name || ''
    let html = `<b style="color:#f2ecde;font-size:14px">${escapeHtml(node.name || '')}</b>`
    if (catName) {
      html += `<br/><span style="color:#79838d">${escapeHtml(t('result.graph.type'))}: </span>${escapeHtml(catName)}`
    }
    if (node.value) {
      html += `<br/><span style="color:#79838d">${escapeHtml(t('result.graph.detail'))}: </span>${escapeHtml(node.value)}`
    }
    return html
  }

  return {
    backgroundColor: 'transparent',
    tooltip: {
      trigger: 'item',
      confine: true,
      backgroundColor: 'rgba(17, 26, 35, 0.96)',
      borderColor: 'rgba(233, 226, 208, 0.18)',
      borderWidth: 1,
      padding: [10, 12] as [number, number],
      textStyle: { color: '#f2ecde', fontSize: 12 },
      extraCssText: 'border-radius: 10px; box-shadow: 0 12px 32px rgba(0, 0, 0, 0.5); max-width: 280px; white-space: normal;',
      formatter: tooltipFormatter,
    },
    legend: { show: false },
    animationDuration: 900,
    animationEasingUpdate: 'quinticInOut',
    series: [
      {
        type: 'graph',
        layout: 'force',
        roam: true,
        draggable: true,
        categories: cats.map((cat, index) => ({
          name: cat.name,
          itemStyle: { color: colorForCategory(index) },
        })),
        data,
        links,
        edgeSymbol: ['none', 'arrow'],
        edgeSymbolSize: [0, 6],
        lineStyle: { color: 'rgba(233, 226, 208, 0.16)', width: 1.2, opacity: 0.85 },
        label: { show: false },
        edgeLabel: { show: false, fontSize: 11, color: '#b6b3a4' },
        emphasis: {
          focus: 'adjacency',
          label: { show: true },
          lineStyle: { width: 2.4, color: '#ff8a3d', opacity: 0.95 },
          edgeLabel: { show: false },
        },
        force: {
          initLayout: 'none',
          repulsion,
          gravity: 0.11,
          edgeLength,
          friction: 0.2,
          layoutAnimation: true,
        },
      },
    ],
  }
}

const renderChart = (fresh = false) => {
  const el = canvasRef.value
  if (!el) return
  if (!visible.value.nodes.length) {
    chart?.dispose()
    chart = null
    return
  }
  if (fresh && chart) {
    chart.dispose()
    chart = null
  }
  if (!chart || chart.getDom() !== el) {
    chart = echarts.init(el)
  }
  chart.setOption(buildOption(el.clientWidth || 800, el.clientHeight || 480), true)
}

const resetView = () => {
  renderChart(true)
}

const handleResize = () => {
  chart?.resize()
}

watch(
  () => [visible.value, locale.value],
  async () => {
    await nextTick()
    renderChart()
  },
  { immediate: true }
)

onMounted(() => {
  void nextTick(() => renderChart())
})

window.addEventListener('resize', handleResize)

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  chart?.dispose()
  chart = null
})
</script>
