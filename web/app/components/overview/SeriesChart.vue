<script setup lang="ts">
const props = defineProps<{ start: string, end: string }>()
const { t, locale } = useI18n()
const models = useQueryState('models', 'champion,challenger,baseline')
const active = computed(() => models.value.split(',').filter(Boolean))
const roles = ['champion', 'challenger', 'baseline'] as const
const query = computed(() => ({ start: props.start, end: props.end }))
const { data, pending, error } = useFetch<OverviewSeries>('/api/overview/series', { query })

function toggle(role: string, on: boolean) {
  const set = new Set(active.value)
  if (on) set.add(role)
  else set.delete(role)
  models.value = roles.filter(r => set.has(r)).join(',')
}

const rows = computed(() => (data.value?.points ?? []).map(p => ({ ...p, time: formatZurichTime(p.time, locale.value) })))
const columns = ['time', 'actual', ...roles]
const tomorrow = zurichDay(1)

const option = computed(() => {
  const pts = data.value?.points ?? []
  const vals = pts.flatMap(p => [p.actual, ...roles.filter(r => active.value.includes(r)).map(r => p[r])]).filter((v): v is number => v != null)
  const lo = vals.length ? Math.floor(Math.min(...vals) * 0.95) : 0
  const hi = vals.length ? Math.ceil(Math.max(...vals) * 1.02) : 1
  const line = (role: 'actual' | Role, name: string) => ({
    name, type: 'line', showSymbol: false, symbol: palette[role].symbol, connectNulls: false,
    color: seriesColor(role), lineStyle: { type: palette[role].dash, width: role === 'actual' ? 2.5 : 1.8 },
    data: pts.map(p => p[role]),
  })
  const forecastOnly = t('pages.overview.series.forecastOnly')
  return {
    xAxis: { type: 'category', data: rows.value.map(r => r.time), boundaryGap: false },
    yAxis: { type: 'value', name: 'MW', min: lo, max: hi },
    tooltip: {
      trigger: 'axis',
      formatter: (ps: { seriesName: string, seriesType: string, value: number | null, marker: string, axisValueLabel: string }[]) =>
        `${ps[0]?.axisValueLabel ?? ''}<br>${ps.filter(p => p.seriesType !== 'bar').map(p => `${p.marker}${p.seriesName}: ${formatMw(p.value, locale.value)}`).join('<br>')}`,
    },
    series: [
      line('actual', t('pages.overview.series.actual')),
      ...roles.filter(r => active.value.includes(r)).map(r => line(r, t(`pages.roles.${r}`))),
      {
        name: forecastOnly, type: 'bar', barCategoryGap: 0, silent: true, itemStyle: { color: seriesColor('actual'), opacity: 0.1 },
        data: pts.map(p => (p.time.slice(0, 10) >= tomorrow || p.actual == null ? hi : null)),
      },
    ],
  }
})
</script>

<template>
  <UiCard :title="t('pages.overview.series.title')">
    <div class="mb-3 flex flex-wrap gap-x-6 gap-y-2" role="group" :aria-label="t('pages.overview.series.models')">
      <UiToggle v-for="r in roles" :key="r" :model-value="active.includes(r)" :label="t(`pages.roles.${r}`)" @update:model-value="toggle(r, $event)" />
    </div>
    <UiDataState :pending="pending" :error="error">
      <ChartBaseChart :option="option" :rows="rows" :columns="columns" :aria-label="t('pages.overview.series.aria')" filename="winterload-series.csv" />
    </UiDataState>
  </UiCard>
</template>
