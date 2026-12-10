<script setup lang="ts">
const { t } = useI18n()
const compare = useQueryState('compare', '')
</script>

<template>
  <section class="flex flex-col gap-4" :aria-label="t('pages.forecast.compare.title')">
    <div class="flex flex-wrap items-end gap-3">
      <ForecastDayPicker :label="t('pages.forecast.compare.label')" :model-value="compare" @update:model-value="compare = $event" />
      <UiButton v-if="compare" variant="secondary" @click="compare = ''">{{ t('pages.forecast.compare.clear') }}</UiButton>
    </div>
    <ForecastChart v-if="compare" :day="compare" />
  </section>
</template>
