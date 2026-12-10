<script setup lang="ts">
import type { RouteLocationRaw } from 'vue-router'
defineProps<{ label: string, value: string, to?: RouteLocationRaw }>()
</script>

<template>
  <component :is="to ? 'NuxtLink' : 'p'" :to="to" class="story-stat -m-2 inline-flex min-h-11 flex-col p-2" :class="{ 'story-link': to }">
    <span class="text-sm text-muted">{{ label }}</span>
    <span class="text-lead font-semibold tabular-nums">{{ value }}</span>
  </component>
</template>
