<script setup lang="ts">
const props = defineProps<{ day: string }>()
const { t, locale } = useI18n()
const { scenario } = useScenario()
const { data, pending, error } = useForecast(toRef(props, 'day'), scenario)
const highlight = useState<string | null>('forecast-hour', () => null)
// Okabe-Ito, cycled; the table fallback and tooltip carry the names, so colour is not the only cue.
const colors = ['#0072B2', '#E69F00', '#009E73', '#D55E00', '#CC79A7', '#56B4E9', '#F0E442', '#999999']
const hours = computed(() => (data.value?.hours ?? []).filter(h => h.contributions))
const features = computed(() => [...new Set(hours.value.flatMap(h => Object.keys(h.contributions ?? {})))])
const labels = computed(() => hours.value.map(h => formatZurichTime(h.time, locale.value).slice(-5)))
const rows = computed(() => hours.value.map((h, i) => ({ time: labels.value[i], ...h.contributions })))
const option = computed(() => ({
  xAxis: { type: 'category', data: labels.value },
  yAxis: { type: 'value', name: 'MW' },
  series: [
    ...features.value.map((f, i) => ({ name: f, type: 'bar', stack: 'contrib', color: colors[i % colors.length], data: hours.value.map(h => h.contributions?.[f] ?? null) })),
    ...(data.value?.expected_value == null
      ? []
      : [{ name: t('pages.forecast.contrib.expected'), type: 'line', showSymbol: false, color: seriesColor('actual'), lineStyle: { type: 'dashed' }, data: hours.value.map(() => data.value?.expected_value) }]),
  ],
}))
</script>

<template>
  <UiCard :title="t('pages.forecast.contrib.title')">
    <p class="mb-2 text-sm text-muted">{{ t('pages.forecast.contrib.hint') }} {{ t('pages.forecast.contrib.click') }}</p>
    <UiDataState :pending="pending" :error="error">
      <ChartBaseChart v-if="hours.length" :option="option" :rows="rows" :columns="['time', ...features]" :aria-label="t('pages.forecast.contrib.aria', { day: props.day })" :filename="`winterload-contributions-${props.day}.csv`" @point-click="highlight = hours[$event.dataIndex]?.time ?? null" />
      <UiCallout v-else>{{ t('pages.forecast.contrib.none') }}</UiCallout>
    </UiDataState>
  </UiCard>
</template>
