<script setup lang="ts">
const { t } = useI18n()
const { start, end, error, setRange, preset } = useDateRange(-29, 0)
useHead({ title: () => t('pages.runs.title') })
</script>

<template>
  <div class="flex flex-col gap-6">
    <h1 class="text-3xl font-bold">{{ t('pages.runs.title') }}</h1>
    <OverviewRangePicker :start="start" :end="end" :error="error" @range="setRange" @preset="preset" />
    <RunsTable v-if="!error" :start="start" :end="end" />
  </div>
</template>
