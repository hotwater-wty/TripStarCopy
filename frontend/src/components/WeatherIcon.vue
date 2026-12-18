<template>
  <svg viewBox="0 0 64 64" fill="none" aria-hidden="true">
    <template v-if="kind === 'sunny'">
      <circle cx="32" cy="32" r="11" fill="#ffb25e" />
      <g stroke="#ffb25e" stroke-width="3.2" stroke-linecap="round">
        <path d="M32 8v7M32 49v7M8 32h7M49 32h7M15 15l5 5M44 44l5 5M49 15l-5 5M20 44l-5 5" />
      </g>
    </template>
    <template v-else-if="kind === 'partly-cloudy'">
      <circle cx="24" cy="24" r="9" fill="#ffb25e" />
      <g stroke="#ffb25e" stroke-width="2.8" stroke-linecap="round">
        <path d="M24 6v5M24 37v5M6 24h5M37 24h5M11 11l3.6 3.6M33.4 33.4L37 37M37 11l-3.6 3.6M14.6 33.4L11 37" />
      </g>
      <path d="M22 50h26a10 10 0 0 0 1.6-19.9A13 13 0 0 0 24.4 26 12.5 12.5 0 0 0 22 50z" fill="#c9d3db" />
    </template>
    <template v-else-if="kind === 'cloudy'">
      <path d="M18 46h30a11 11 0 0 0 1.8-21.9A14 14 0 0 0 22 20 13 13 0 0 0 18 46z" fill="#c9d3db" />
    </template>
    <template v-else-if="kind === 'overcast'">
      <path d="M30 30h22a9 9 0 0 0 1.4-17.8A11.5 11.5 0 0 0 31 9.5 10.5 10.5 0 0 0 30 30z" fill="#8f9ba4" />
      <path d="M16 50h30a11 11 0 0 0 1.8-21.9A14 14 0 0 0 20 24 13 13 0 0 0 16 50z" fill="#c9d3db" />
    </template>
    <template v-else-if="kind === 'rain'">
      <path d="M18 42h30a11 11 0 0 0 1.8-21.9A14 14 0 0 0 22 16 13 13 0 0 0 18 42z" fill="#c9d3db" />
      <g stroke="#7bc0e8" stroke-width="3" stroke-linecap="round">
        <path d="M24 49l-3 7M35 49l-3 7M46 49l-3 7" />
      </g>
    </template>
    <template v-else-if="kind === 'snow'">
      <path d="M18 40h30a11 11 0 0 0 1.8-21.9A14 14 0 0 0 22 14 13 13 0 0 0 18 40z" fill="#c9d3db" />
      <g stroke="#dbe9f2" stroke-width="2.4" stroke-linecap="round">
        <path d="M24 48v8M20 52h8M21 49l6 6M27 49l-6 6M42 48v8M38 52h8M39 49l6 6M45 49l-6 6" />
      </g>
    </template>
    <template v-else>
      <circle cx="32" cy="32" r="16" stroke="#79838d" stroke-width="2.4" stroke-dasharray="4 5" />
      <path d="M26 32h12M32 26v12" stroke="#79838d" stroke-width="2.4" stroke-linecap="round" />
    </template>
  </svg>
</template>

<script setup lang="ts">
import type { WeatherKind } from '@/utils/format'

defineProps<{ kind: WeatherKind }>()
</script>
