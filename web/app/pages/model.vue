<script setup lang="ts">
const { t } = useI18n()
useHead({ title: () => t('pages.model.title') })
</script>

<template>
  <div class="flex flex-col gap-12">
    <h1 class="text-h1">{{ t('pages.model.title') }}</h1>
    <ModelChampionCard />
    <ModelDriftCard />
    <ModelMonitoringHistory />
  </div>
</template>
