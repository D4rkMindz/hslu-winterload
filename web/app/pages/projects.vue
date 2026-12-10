<script setup lang="ts">
const { t } = useI18n()
useHead({ title: () => t('pages.projects.title') })
const projects = ['winterload', 'pfas', 'fallenKingdom'] as const
const href = { winterload: 'projects/winterload', pfas: 'projects/pfas', fallenKingdom: 'projects/fallen-kingdom' }
</script>

<template>
  <div class="flex flex-col gap-12">
    <h1 class="text-h1">{{ t('pages.projects.title') }}</h1>
    <ul class="border-t border-line">
      <li v-for="p in projects" :key="p">
        <a :href="`https://darker.dev/${href[p]}`" rel="noopener" class="group flex min-h-11 flex-col gap-2 border-b border-line py-6 transition-colors duration-180 hover:bg-surface md:px-4">
          <span class="text-h3">{{ t(`pages.projects.${p}.name`) }} <span aria-hidden="true" class="inline-block transition-transform duration-320 ease-out-expo group-hover:translate-x-1">↗</span></span>
          <span class="text-sm text-muted">{{ t(`pages.projects.${p}.meta`) }}</span>
          <span>{{ t(`pages.projects.${p}.text`) }}</span>
          <span class="mt-auto text-sm font-medium">{{ t(`pages.projects.${p}.status`) }}</span>
        </a>
      </li>
    </ul>
    <a href="https://darker.dev" rel="noopener" class="inline-flex min-h-11 items-center underline">{{ t('pages.projects.all') }}</a>
  </div>
</template>
