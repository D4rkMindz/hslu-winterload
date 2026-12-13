<script setup lang="ts">
const { t } = useI18n()
const day = useQueryState('day', zurichDay(1))
useHead({ title: () => t('pages.forecast.title') })
</script>

<template>
  <div class="flex flex-col gap-12">
    <h1 class="text-h1">{{ t('pages.forecast.title') }}</h1>
    <div class="flex flex-wrap items-end gap-3">
      <ForecastDayPicker :label="t('pages.forecast.day')" :model-value="day" @update:model-value="day = $event" />
      <UiShareButton :label="t('pages.forecast.share')" />
    </div>
    <UiCallout>{{ t('pages.forecast.edge', { first: FIRST_FORECAST_DAY }) }}</UiCallout>
    <ForecastScenarioControls :day="day" />
    <ForecastDeltaStrip :day="day" />
    <ForecastChart :day="day" />
    <ForecastCompareDay />
    <ForecastContributionsChart :day="day" />
    <ForecastInputsTable :day="day" />
  </div>
</template>
