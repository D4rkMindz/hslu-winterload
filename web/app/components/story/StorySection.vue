<script setup lang="ts">
// One story section; `ok` false shows the unavailable text instead of the live part.
defineProps<{ id: string, title: string, to: string, linkText: string, ok: boolean }>()
const { t } = useI18n()
</script>

<template>
  <section :id="id" :aria-labelledby="`${id}-h`" class="story-section scroll-mt-4 border-b border-line py-10">
    <h2 :id="`${id}-h`" class="mb-3 text-2xl font-semibold">{{ title }}</h2>
    <div class="max-w-prose space-y-3 text-fg"><slot name="text" /></div>
    <div class="mt-4">
      <slot v-if="ok" />
      <UiCallout v-else variant="warning">{{ t('story.unavailable') }}</UiCallout>
    </div>
    <NuxtLink :to="to" class="mt-4 inline-flex min-h-11 items-center underline">{{ linkText }}</NuxtLink>
  </section>
</template>

<style scoped>
@media (prefers-reduced-motion: no-preference) {
  .story-section { animation: story-in 0.5s ease-out both; }
  @keyframes story-in { from { opacity: 0; transform: translateY(12px); } }
}
</style>
