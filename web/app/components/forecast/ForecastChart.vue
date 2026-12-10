<script setup lang="ts">
const props = defineProps<{ day: string }>()
const { t, locale } = useI18n()
const { scenario } = useScenario()
const { data, pending, error } = useForecast(toRef(props, 'day'), scenario)
const hours = computed(() => data.value?.hours ?? [])
const rows = computed(() => hours.value.map(h => ({ time: formatZurichTime(h.time, locale.value), actual: h.actual, champion: h.champion, baseline: h.baseline, skipped: h.skipped })))
const names = computed(() => ({ actual: t('pages.overview.series.actual'), champion: t('pages.roles.champion'), baseline: t('pages.roles.baseline') }))
const option = computed(() => ({
  xAxis: { type: 'category', data: rows.value.map(r => r.time.slice(-5)), boundaryGap: false },
  yAxis: { type: 'value', name: 'MW', scale: true },
  series: (['actual', 'champion', 'baseline'] as const).map(r => ({
    name: names.value[r], type: 'line', showSymbol: r === 'champion', symbol: palette[r].symbol, color: seriesColor(r),
    lineStyle: { type: palette[r].dash, width: r === 'actual' ? 2.5 : 1.8 }, data: rows.value.map(x => x[r]),
  })),
}))
</script>

<template>
  <UiCard :title="t('pages.forecast.chart.title', { day: props.day })">
    <UiDataState :pending="pending" :error="error">
      <template v-if="data">
        <div v-if="data.in_sample" class="mb-3">
          <UiBadge variant="warning"><Icon name="lucide:info" size="14" class="mr-1" aria-hidden="true" />{{ t('pages.forecast.chart.inSample') }}</UiBadge>
          <p class="mt-1 text-sm">{{ t('pages.forecast.chart.inSampleNote', { end: data.training_end ?? '-', source: data.training_end_source ? t(`pages.forecast.chart.source.${data.training_end_source}`) : '-' }) }}</p>
        </div>
        <p class="mb-2 font-mono text-sm text-muted">{{ data.model_id }}</p>
        <ChartBaseChart :option="option" :rows="rows" :columns="['time', 'actual', 'champion', 'baseline', 'skipped']" :aria-label="t('pages.forecast.chart.aria', { day: props.day })" :filename="`winterload-forecast-${props.day}.csv`" />
      </template>
    </UiDataState>
  </UiCard>
</template>
