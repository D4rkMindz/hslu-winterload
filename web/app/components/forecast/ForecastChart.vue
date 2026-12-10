<script setup lang="ts">
const props = defineProps<{ day: string }>()
const { t, locale } = useI18n()
const { scenario } = useScenario()
const { data, pending, error } = useForecast(toRef(props, 'day'), scenario)
const changed = computed(() => !isDefaultScenario(scenario.value))
// Same key as the plain forecast when unchanged, so the fetch dedupes.
const { data: base } = useForecast(toRef(props, 'day'), computed(() => (changed.value ? DEFAULT_SCENARIO : scenario.value)))
const ghostName = computed(() => t('pages.forecast.chart.noChange'))
const hours = computed(() => data.value?.hours ?? [])
const rows = computed(() => hours.value.map((h, i) => ({ time: formatZurichTime(h.time, locale.value), noChange: base.value?.hours[i]?.champion ?? null, actual: h.actual, champion: h.champion, baseline: h.baseline, skipped: h.skipped })))
const names = computed(() => ({ actual: t('pages.overview.series.actual'), champion: t('pages.roles.champion'), baseline: t('pages.roles.baseline') }))
const option = computed(() => ({
  tooltip: { trigger: 'axis', valueFormatter: (v: unknown) => (typeof v === 'number' ? formatMw(v, locale.value) : '—') },
  xAxis: { type: 'category', data: rows.value.map(r => r.time.slice(-5)), boundaryGap: false },
  yAxis: { type: 'value', name: 'MW', scale: true },
  series: [
    ...(['actual', 'champion', 'baseline'] as const).map(r => ({
      name: names.value[r], type: 'line', showSymbol: r === 'champion', symbol: palette[r].symbol, color: seriesColor(r),
      z: 3, lineStyle: { type: palette[r].dash, width: r === 'actual' ? 2.5 : 1.8 }, data: rows.value.map(x => x[r]),
    })),
    ...(changed.value
      ? [{ name: ghostName.value, type: 'line', showSymbol: false, color: seriesColor('--muted'), z: 1, lineStyle: { type: 'dashed', width: 1.5 }, data: rows.value.map(x => x.noChange) }]
      : []),
  ],
}))
</script>

<template>
  <UiCard :title="t('pages.forecast.chart.title', { day: props.day })">
    <UiDataState :pending="pending" :error="error">
      <template v-if="data">
        <div v-if="data.in_sample" class="mb-3">
          <UiBadge variant="warning"><Icon name="lucide:info" size="14" class="mr-1" aria-hidden="true" />{{ t('pages.forecast.chart.inSampleBadge') }}</UiBadge>
          <p class="mt-1 text-sm">{{ t('pages.forecast.chart.inSampleNote', { end: data.training_end ?? '-', source: data.training_end_source ? t(`pages.forecast.chart.source.${data.training_end_source}`) : '-' }) }}</p>
        </div>
                <ChartBaseChart :option="option" :rows="rows" :columns="changed ? ['time', 'actual', 'champion', 'noChange', 'baseline', 'skipped'] : ['time', 'actual', 'champion', 'baseline', 'skipped']" :aria-label="t('pages.forecast.chart.aria', { day: props.day })" :filename="`winterload-forecast-${props.day}.csv`" />
        <p class="mt-3 flex flex-wrap items-center gap-2 text-sm text-muted">
          <span>{{ t('pages.forecast.chart.context', { id: data.model_id, end: data.training_end ?? '-' }) }}</span>
          <NuxtLink :to="modelLink()" class="font-medium text-fg underline underline-offset-2">{{ t('pages.forecast.chart.modelLink') }}</NuxtLink>
        </p>
      </template>
    </UiDataState>
  </UiCard>
</template>
