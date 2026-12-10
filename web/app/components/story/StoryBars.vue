<script setup lang="ts">
// Horizontal bars; the value is always also printed as text.
const props = defineProps<{ items: { label: string, value: number | null, text: string }[], max: number }>()
const pct = (v: number | null) => (v == null || props.max <= 0 ? 0 : Math.min(100, (v / props.max) * 100))
</script>

<template>
  <ul class="space-y-2">
    <li v-for="i in items" :key="i.label">
      <div class="flex justify-between gap-4 text-sm"><span>{{ i.label }}</span><span class="font-mono">{{ i.text }}</span></div>
      <div class="h-3 rounded bg-surface" aria-hidden="true"><div class="h-3 rounded bg-primary" :style="{ width: `${pct(i.value)}%` }" /></div>
    </li>
  </ul>
</template>
