<script setup lang="ts">
// One story section; `ok` false shows the unavailable text instead of the live part.
defineProps<{ id: string, title: string, to: string, linkText: string, ok: boolean }>()
const { t } = useI18n()
</script>

<template>
  <section :id="id" :aria-labelledby="`${id}-h`" class="story-section scroll-mt-20 py-10">
    <h2 :id="`${id}-h`" class="mb-6 max-w-[30ch] border-t-2 border-line-strong pt-4 text-h2">{{ title }}</h2>
    <div class="max-w-prose space-y-3 text-fg"><slot name="text" /></div>
    <div class="mt-4">
      <slot v-if="ok" />
      <UiCallout v-else variant="warning">{{ t('story.unavailable') }}</UiCallout>
    </div>
    <NuxtLink :to="to" class="group mt-4 inline-flex min-h-11 items-center gap-2 font-medium"><span class="link-draw">{{ linkText }}</span><span aria-hidden="true" class="transition-transform duration-320 ease-out-expo group-hover:translate-x-1">→</span></NuxtLink>
  </section>
</template>

<style scoped>
@media (prefers-reduced-motion: no-preference) {
  .story-section { animation: story-in 0.64s cubic-bezier(0.16, 1, 0.3, 1) both; }
  @keyframes story-in { from { opacity: 0; transform: translateY(12px); } }
}
</style>
