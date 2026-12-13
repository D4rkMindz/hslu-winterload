<script setup lang="ts">
import type { RouteLocationRaw } from 'vue-router'
// Horizontal bars; the value is always also printed as text.
const props = defineProps<{ items: { label: string, value: number | null, text: string, color?: string }[], max: number, to?: RouteLocationRaw, loading?: boolean }>()
const pct = (v: number | null) => (v == null || props.max <= 0 ? 0 : Math.min(100, (v / props.max) * 100))
</script>

<template>
  <component :is="to ? 'NuxtLink' : 'div'" :to="to" class="block" :class="{ 'story-link -m-2 p-2': to }" :aria-busy="loading">
    <ul class="space-y-2">
      <li v-for="i in items" :key="i.label">
        <div class="flex justify-between gap-4 text-sm"><span>{{ i.label }}</span><UiSkeleton v-if="loading" inline class="h-4 w-12" /><span v-else class="tabular-nums">{{ i.text }}</span></div>
        <div class="h-3 bg-surface" aria-hidden="true"><div class="h-3" :style="{ width: `${pct(i.value)}%`, background: `var(${i.color ?? '--chart-champion'})` }" /></div>
      </li>
    </ul>
  </component>
</template>
