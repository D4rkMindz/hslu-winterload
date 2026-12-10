<script setup lang="ts">
const { t } = useI18n()
const { start, end, error, setRange, preset } = useDateRange(-6, 1)
useHead({ title: () => t('pages.overview.title') })
</script>

<template>
  <div class="flex flex-col gap-6">
    <h1 class="text-3xl font-bold">{{ t('pages.overview.title') }}</h1>
    <OverviewRangePicker :start="start" :end="end" :error="error" @range="setRange" @preset="preset" />
    <template v-if="!error">
      <OverviewSeriesChart :start="start" :end="end" />
      <OverviewErrorHeatmap :start="start" :end="end" />
    </template>
    <OverviewKpiCards />
    <OverviewWeatherCard />
  </div>
</template>
