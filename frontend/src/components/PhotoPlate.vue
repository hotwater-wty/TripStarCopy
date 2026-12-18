<template>
  <div class="photo">
    <div class="plate" aria-hidden="true">
      <span class="plate-seal">{{ seal }}</span>
      <span class="plate-name">{{ name }}</span>
    </div>
    <img
      v-if="!failed && src"
      :src="src"
      :alt="alt ?? name"
      loading="lazy"
      @error="failed = true"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { getPhotoUrl } from '@/services/api'

const props = defineProps<{
  name: string
  city?: string
  alt?: string
}>()

const failed = ref(false)
const src = computed(() => (props.name ? getPhotoUrl(props.name, props.city) : ''))
const seal = computed(() => Array.from(props.name || '')[0] ?? '·')

watch(src, () => {
  failed.value = false
})
</script>
