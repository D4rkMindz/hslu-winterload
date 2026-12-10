<script setup lang="ts">
defineProps<{ title?: string }>()
</script>

<template>
  <section class="rounded-lg border border-line bg-surface p-4">
    <h2 v-if="title" class="mb-3 text-lg font-semibold">{{ title }}</h2>
    <slot />
  </section>
</template>
