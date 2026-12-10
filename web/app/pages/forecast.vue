<script setup lang="ts">
const { t } = useI18n()
const day = useQueryState('day', zurichDay(1))
useHead({ title: () => t('pages.forecast.title') })
</script>

<template>
  <div class="flex flex-col gap-6">
    <h1 class="text-3xl font-bold">{{ t('pages.forecast.title') }}</h1>
    <ForecastDayPicker :label="t('pages.forecast.day')" :model-value="day" @update:model-value="day = $event" />
    <UiCallout>{{ t('pages.forecast.edge', { first: FIRST_FORECAST_DAY }) }}</UiCallout>
    <ForecastScenarioControls />
    <ForecastChart :day="day" />
    <ForecastCompareDay />
    <ForecastContributionsChart :day="day" />
    <ForecastInputsTable :day="day" />
  </div>
</template>
