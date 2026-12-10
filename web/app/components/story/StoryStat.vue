<script setup lang="ts">
defineProps<{ label: string, value: string }>()
</script>

<template>
  <p class="inline-flex flex-col rounded-lg border border-line bg-surface px-4 py-2">
    <span class="text-sm text-muted">{{ label }}</span>
    <span class="font-mono text-xl font-semibold">{{ value }}</span>
  </p>
</template>
