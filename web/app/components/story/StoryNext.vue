<script setup lang="ts">
const { t } = useI18n()
const tomorrow = zurichDay(1)
const cards = computed(() => [
  { k: 'explore', to: overviewLink(zurichDay(-29), zurichDay(0)), icon: 'lucide:chart-line' },
  { k: 'play', to: forecastLink(tomorrow), icon: 'lucide:sliders-horizontal' },
  { k: 'inspect', to: modelLink(), icon: 'lucide:brain-circuit' },
  { k: 'projects', to: '/projects', icon: 'lucide:folder-open' },
])
</script>

<template>
  <section aria-labelledby="next-h" class="py-10">
    <h2 id="next-h" class="mb-6 max-w-[30ch] border-t-2 border-line-strong pt-4 text-h2">{{ t('story.next.title') }}</h2>
    <ul class="border-t border-line">
      <li v-for="c in cards" :key="c.k">
        <NuxtLink :to="c.to" class="group flex min-h-11 items-center justify-between gap-6 border-b border-line py-5 transition-colors duration-180 hover:bg-surface md:px-4">
          <span class="flex flex-col gap-1">
            <Icon :name="c.icon" aria-hidden="true" />
            <span class="text-h3">{{ t(`story.next.${c.k}.title`) }}</span>
            <span class="text-sm text-muted">{{ t(`story.next.${c.k}.text`) }}</span>
          </span>
          <span aria-hidden="true" class="text-lead transition-transform duration-320 ease-out-expo group-hover:translate-x-1">→</span>
        </NuxtLink>
      </li>
    </ul>
  </section>
</template>
