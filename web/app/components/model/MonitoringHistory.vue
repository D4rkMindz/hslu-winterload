<script setup lang="ts">
const { t, locale } = useI18n()
const { data, pending, error } = useFetch<Drift>('/api/drift', { query: { days: 90 } })
const hist = computed(() => [...(data.value?.history ?? [])].sort((a, b) => a.started_at.localeCompare(b.started_at)))
const rows = computed(() => hist.value.map(h => ({
  time: formatZurichTime(h.started_at, locale.value), drift_share: h.drift_share, threshold_share: h.threshold_share,
  model_mape_7d: h.model_mape_7d, baseline_mape_7d: h.baseline_mape_7d,
})))
const x = computed(() => ({ type: 'category', data: rows.value.map(r => r.time.slice(0, 10)), boundaryGap: false }))
const ser = (key: keyof typeof rows.value[number], name: string, role: string, dash: 'solid' | 'dashed' | 'dotted', symbol: string) => ({
  name, type: 'line', symbol, color: seriesColor(role), lineStyle: { type: dash }, data: rows.value.map(r => r[key]),
})
const driftOption = computed(() => ({
  xAxis: x.value, yAxis: { type: 'value', min: 0, max: 1 },
  series: [ser('drift_share', t('pages.model.history.driftShare'), 'champion', 'solid', 'diamond'), ser('threshold_share', t('pages.model.history.threshold'), '--chart-error', 'dashed', 'none')],
}))
const mapeOption = computed(() => ({
  xAxis: x.value, yAxis: { type: 'value', name: '%', axisLabel: { formatter: (v: number) => (v * 100).toFixed(0) } },
  series: [ser('model_mape_7d', t('pages.roles.champion'), 'champion', 'solid', 'diamond'), ser('baseline_mape_7d', t('pages.roles.baseline'), 'baseline', 'dotted', 'rect')],
}))
</script>

<template>
  <UiCard :title="t('pages.model.history.title')">
    <UiDataState :pending="pending" :error="error">
      <div v-if="rows.length" class="grid gap-6 lg:grid-cols-2">
        <ChartBaseChart :option="driftOption" :rows="rows" :columns="['time', 'drift_share', 'threshold_share']" :aria-label="t('pages.model.history.driftAria')" filename="winterload-drift.csv" />
        <ChartBaseChart :option="mapeOption" :rows="rows" :columns="['time', 'model_mape_7d', 'baseline_mape_7d']" :aria-label="t('pages.model.history.mapeAria')" filename="winterload-monitoring-mape.csv" />
      </div>
      <UiCallout v-else>{{ t('pages.model.history.none') }}</UiCallout>
    </UiDataState>
  </UiCard>
</template>
