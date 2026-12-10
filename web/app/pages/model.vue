<script setup lang="ts">
const { t } = useI18n()
useHead({ title: () => t('pages.model.title') })
</script>

<template>
  <div class="flex flex-col gap-6">
    <h1 class="text-3xl font-bold">{{ t('pages.model.title') }}</h1>
    <ModelChampionCard />
    <ModelDriftCard />
    <ModelMonitoringHistory />
  </div>
</template>
