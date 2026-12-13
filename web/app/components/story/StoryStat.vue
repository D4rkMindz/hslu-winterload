<script setup lang="ts">
import type { RouteLocationRaw } from 'vue-router'
defineProps<{ label: string, value: string, to?: RouteLocationRaw, loading?: boolean }>()
</script>

<template>
  <component :is="to ? 'NuxtLink' : 'p'" :to="to" class="story-stat -m-2 inline-flex min-h-11 flex-col p-2" :class="{ 'story-link': to }" :aria-busy="loading">
    <span class="text-sm text-muted">{{ label }}</span>
    <UiSkeleton v-if="loading" class="mt-1 h-7 w-32" />
    <span v-else class="text-lead font-semibold tabular-nums">{{ value }}</span>
  </component>
</template>
