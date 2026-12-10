<script setup lang="ts">
defineProps<{ title?: string }>()
</script>

<template>
  <section class="border-t-2 border-line-strong pt-4">
    <h2 v-if="title" class="mb-6 max-w-[30ch] text-h3">{{ title }}</h2>
    <slot />
  </section>
</template>
