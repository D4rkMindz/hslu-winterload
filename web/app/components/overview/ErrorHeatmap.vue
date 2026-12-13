<script setup lang="ts">
const props = defineProps<{ start: string, end: string }>()
const { t, locale } = useI18n()
const roleState = useQueryState('role', 'champion')
const role = computed({ get: () => roleState.value as Role, set: (v: Role) => { roleState.value = v } })
const query = computed(() => ({ start: props.start, end: props.end, role: role.value }))
const { data, status, error } = useFetch<OverviewHeatmap>('/api/overview/heatmap', { query, server: false, lazy: true })
const days = computed(() => [0, 1, 2, 3, 4, 5, 6].map(d => t(`pages.overview.heatmap.weekdays.${d}`)))
const options = computed(() => (['champion', 'challenger', 'baseline'] as const).map(r => ({ value: r, label: t(`pages.roles.${r}`) })))
const rows = computed(() => (data.value?.cells ?? []).map(c => ({ weekday: days.value[c.weekday], hour: c.hour, mape: c.mape == null ? '' : +(c.mape * 100).toFixed(2), n: c.n })))
const option = computed(() => {
  const cells = data.value?.cells ?? []
  // 95th percentile, so a few outlier cells do not wash out the rest; larger values clamp to the darkest colour.
  const v = cells.map(c => (c.mape ?? 0) * 100).sort((a, b) => a - b)
  const max = Math.max(1, Math.ceil(v[Math.floor(v.length * 0.95)] ?? 1))
  return {
    xAxis: { type: 'category', data: Array.from({ length: 24 }, (_, h) => h), name: t('pages.overview.heatmap.hour'), splitArea: { show: true } },
    yAxis: { type: 'category', data: days.value, inverse: true },
    legend: { show: false },
    toolbox: { show: false },
    dataZoom: [],
    grid: { left: 56, right: 24, top: 16, bottom: 96 },
    tooltip: {
      trigger: 'item',
      formatter: (p: { value: [number, number, number | string, number] }) =>
        `${days.value[p.value[1]]} ${p.value[0]}:00<br>MAPE: ${p.value[2] === '-' ? '-' : formatPercent(Number(p.value[2]) / 100, locale.value)}<br>n: ${p.value[3]}`,
    },
    // Sequential ramp from the plane to forecast blue (darker.dev: data is blue); the value is also in the tooltip and the table.
    visualMap: { type: 'continuous', dimension: 2, min: 0, max, calculable: true, orient: 'horizontal', left: 'center', bottom: 0, text: ['MAPE %', '0'], outOfRange: { color: [seriesColor('--data')] }, inRange: { color: [seriesColor('--surface'), seriesColor('--band'), seriesColor('--data')] } },
    series: [{ name: 'MAPE', type: 'heatmap', data: cells.map(c => [c.hour, c.weekday, c.mape == null ? '-' : c.mape * 100, c.n]) }],
  }
})
</script>

<template>
  <UiCard :title="t('pages.overview.heatmap.title')">
    <UiSelect v-model="role" :label="t('pages.overview.heatmap.role')" :options="options" class="mb-3 max-w-xs" />
    <UiDataState :status="status" :error="error">
      <ChartBaseChart :option="option" :rows="rows" :columns="['weekday', 'hour', 'mape', 'n']" :aria-label="t('pages.overview.heatmap.aria')" filename="winterload-heatmap.csv" height="22rem" />
    </UiDataState>
  </UiCard>
</template>
