<script setup lang="ts">
const props = defineProps<{ start: string, end: string }>()
const { t, locale } = useI18n()
const role = ref<Role>('champion')
const query = computed(() => ({ start: props.start, end: props.end, role: role.value }))
const { data, pending, error } = useFetch<OverviewHeatmap>('/api/overview/heatmap', { query })
const days = computed(() => [0, 1, 2, 3, 4, 5, 6].map(d => t(`pages.overview.heatmap.weekdays.${d}`)))
const options = computed(() => (['champion', 'challenger', 'baseline'] as const).map(r => ({ value: r, label: t(`pages.roles.${r}`) })))
const rows = computed(() => (data.value?.cells ?? []).map(c => ({ weekday: days.value[c.weekday], hour: c.hour, mape: c.mape == null ? '' : +(c.mape * 100).toFixed(2), n: c.n })))
const option = computed(() => {
  const cells = data.value?.cells ?? []
  const max = Math.max(1, ...cells.map(c => (c.mape ?? 0) * 100))
  return {
    xAxis: { type: 'category', data: Array.from({ length: 24 }, (_, h) => h), name: t('pages.overview.heatmap.hour'), splitArea: { show: true } },
    yAxis: { type: 'category', data: days.value, inverse: true },
    legend: { show: false },
    toolbox: { show: false },
    dataZoom: [],
    grid: { left: 56, right: 24, top: 16, bottom: 72 },
    tooltip: {
      trigger: 'item',
      formatter: (p: { value: [number, number, number | string, number] }) =>
        `${days.value[p.value[1]]} ${p.value[0]}:00<br>MAPE: ${p.value[2] === '-' ? '-' : formatPercent(Number(p.value[2]) / 100, locale.value)}<br>n: ${p.value[3]}`,
    },
    // Sequential yellow-green-blue (ColorBrewer YlGnBu), colour-blind safe; the value is also in the tooltip and the table.
    visualMap: { type: 'continuous', min: 0, max, calculable: true, orient: 'horizontal', left: 'center', bottom: 0, text: ['MAPE %', '0'], inRange: { color: ['#ffffcc', '#41b6c4', '#253494'] } },
    series: [{ name: 'MAPE', type: 'heatmap', data: cells.map(c => [c.hour, c.weekday, c.mape == null ? '-' : c.mape * 100, c.n]) }],
  }
})
</script>

<template>
  <UiCard :title="t('pages.overview.heatmap.title')">
    <UiSelect v-model="role" :label="t('pages.overview.heatmap.role')" :options="options" class="mb-3 max-w-xs" />
    <UiDataState :pending="pending" :error="error">
      <ChartBaseChart :option="option" :rows="rows" :columns="['weekday', 'hour', 'mape', 'n']" :aria-label="t('pages.overview.heatmap.aria')" filename="winterload-heatmap.csv" height="22rem" />
    </UiDataState>
  </UiCard>
</template>
