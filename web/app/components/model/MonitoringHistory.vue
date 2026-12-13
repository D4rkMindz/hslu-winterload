<script setup lang="ts">
import dayjs from 'dayjs'

const { t, locale } = useI18n()
const router = useRouter()
const daysRaw = useQueryState('days', 90)
const days = computed(() => ([30, 90, 365].includes(daysRaw.value) ? daysRaw.value : 90))
const rangeOptions = [30, 90, 365].map(v => ({ value: v, label: t('pages.model.history.range', { n: v }) }))
const { data, status, error } = useFetch<Drift>('/api/drift', { query: { days }, server: false, lazy: true })
const runDay = (iso: string) => dayjs(iso).tz('Europe/Zurich').format('YYYY-MM-DD')
// Forecast link only inside the valid forecast range.
const dayLink = (iso: string) => {
  const d = runDay(iso)
  return forecastDayError(d, zurichDay()) ? null : forecastLink(d)
}
function onPoint(e: { dataIndex: number }) {
  const h = hist.value[e.dataIndex]
  const l = h && dayLink(h.started_at)
  if (l) router.push(l)
}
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
    <UiSelect v-model="daysRaw" :label="t('pages.model.history.rangeLabel')" :options="rangeOptions" class="mb-3 max-w-xs" />
    <UiDataState :status="status" :error="error">
      <div v-if="rows.length" class="grid gap-6 lg:grid-cols-2">
        <ChartBaseChart :option="driftOption" :rows="rows" :columns="['time', 'drift_share', 'threshold_share']" :aria-label="t('pages.model.history.driftAria')" filename="winterload-drift.csv" @point-click="onPoint" />
        <ChartBaseChart :option="mapeOption" :rows="rows" :columns="['time', 'model_mape_7d', 'baseline_mape_7d']" :aria-label="t('pages.model.history.mapeAria')" filename="winterload-monitoring-mape.csv" @point-click="onPoint" />
      </div>
      <details v-if="rows.length" class="mt-3 text-sm">
        <summary class="min-h-11 cursor-pointer py-2">{{ t('pages.model.history.runs') }}</summary>
        <ul class="flex flex-wrap gap-2">
          <li v-for="h in [...hist].reverse()" :key="h.run_id">
            <NuxtLink v-if="dayLink(h.started_at)" :to="dayLink(h.started_at)!" class="inline-flex min-h-11 items-center bg-surface px-3 tabular-nums transition-colors duration-180 hover:bg-sunken">{{ runDay(h.started_at) }}</NuxtLink>
            <span v-else class="inline-flex min-h-11 items-center px-3 tabular-nums text-muted">{{ runDay(h.started_at) }}</span>
          </li>
        </ul>
      </details>
      <UiCallout v-else>{{ t('pages.model.history.none') }}</UiCallout>
    </UiDataState>
  </UiCard>
</template>
