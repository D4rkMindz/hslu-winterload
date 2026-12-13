<script setup lang="ts">
import { biggestMiss } from './biggestMiss'

const props = defineProps<{ start: string, end: string }>()
const emit = defineEmits<{ preset: [days: number] }>()
const { t, locale } = useI18n()
const models = useQueryState('models', 'champion,challenger,baseline')
const active = computed(() => models.value.split(',').filter(Boolean))
const roles = ['champion', 'challenger', 'baseline'] as const
const query = computed(() => ({ start: props.start, end: props.end }))
const { data, status, error } = useFetch<OverviewSeries>('/api/overview/series', { query, server: false, lazy: true })

function toggle(role: string, on: boolean) {
  const set = new Set(active.value)
  if (on) set.add(role)
  else set.delete(role)
  models.value = roles.filter(r => set.has(r)).join(',')
}

const rows = computed(() => (data.value?.points ?? []).map(p => ({ ...p, time: formatZurichTime(p.time, locale.value) })))
const columns = ['time', 'actual', ...roles]
const tomorrow = zurichDay(1)
const miss = computed(() => biggestMiss(data.value?.points ?? []))
const dayOf = (iso: string) => formatZurichTime(iso, 'en').slice(0, 10)
// One link per distinct Zurich day, only inside the valid forecast range.
const days = computed(() => [...new Set((data.value?.points ?? []).map(p => dayOf(p.time)))].filter(d => !forecastDayError(d, zurichDay())))
const onPoint = (e: { dataIndex: number }) => {
  const p = data.value?.points[e.dataIndex]
  if (p) navigateTo(forecastLink(dayOf(p.time)))
}

const option = computed(() => {
  const pts = data.value?.points ?? []
  const vals = pts.flatMap(p => [p.actual, ...roles.filter(r => active.value.includes(r)).map(r => p[r])]).filter((v): v is number => v != null)
  const lo = vals.length ? Math.floor(Math.min(...vals) * 0.95) : 0
  const hi = vals.length ? Math.ceil(Math.max(...vals) * 1.02) : 1
  const line = (role: 'actual' | Role, name: string) => ({
    name, type: 'line', showSymbol: false, symbol: palette[role].symbol, connectNulls: false,
    color: seriesColor(role), lineStyle: { type: palette[role].dash, width: role === 'actual' ? 2.5 : 1.8 },
    data: pts.map(p => p[role]),
    ...(role === 'actual' && miss.value
      ? {
          markArea: {
            silent: true, itemStyle: { color: seriesColor('--chart-error'), opacity: 0.18 },
            data: [[
              { xAxis: rows.value[pts.findIndex(p => dayOf(p.time) === miss.value!.day)]?.time },
              { xAxis: rows.value[pts.findLastIndex(p => dayOf(p.time) === miss.value!.day)]?.time },
            ]],
          },
        }
      : {}),
  })
  const forecastOnly = t('pages.overview.series.forecastOnly')
  return {
    xAxis: { type: 'category', data: rows.value.map(r => r.time), boundaryGap: false },
    yAxis: { type: 'value', name: 'MW', min: lo, max: hi },
    tooltip: {
      trigger: 'axis',
      formatter: (ps: { seriesName: string, seriesType: string, value: number | null, marker: string, axisValueLabel: string }[]) =>
        `${ps[0]?.axisValueLabel ?? ''}<br>${ps.filter(p => p.seriesType !== 'bar').map(p => `${p.marker}${p.seriesName}: ${formatMw(p.value, locale.value)}`).join('<br>')}<br><i>${t('pages.overview.series.clickHint')}</i>`,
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
    <UiCallout v-if="miss" class="mb-3 flex flex-wrap items-center gap-x-4 gap-y-2">
      <span>{{ t('pages.overview.series.biggestMiss', { day: miss.day, mape: formatPercent(miss.mape, locale) }) }}</span>
      <NuxtLink :to="forecastLink(miss.day)" class="inline-flex min-h-11 items-center font-medium text-accent-text underline underline-offset-2">
        {{ t('pages.overview.series.openForecast') }}
      </NuxtLink>
    </UiCallout>
    <UiCallout v-if="data && !data.points.length && status === 'success'" class="mb-3 flex flex-wrap items-center gap-x-4 gap-y-2">
      <span>{{ t('pages.overview.series.empty') }}</span>
      <UiButton variant="secondary" size="md" @click="emit('preset', 30)">{{ t('pages.range.days', { n: 30 }) }}</UiButton>
    </UiCallout>
    <UiDataState :status="status" :error="error">
      <ChartBaseChart :option="option" :rows="rows" :columns="columns" :aria-label="t('pages.overview.series.aria')" filename="winterload-series.csv" @point-click="onPoint" />
      <details v-if="days.length" class="mt-3 text-sm">
        <summary class="min-h-11 cursor-pointer py-2">{{ t('pages.overview.series.days') }}</summary>
        <ul class="flex flex-wrap gap-2">
          <li v-for="d in days" :key="d">
            <NuxtLink :to="forecastLink(d)" class="inline-flex min-h-11 items-center bg-surface px-3 tabular-nums transition-colors duration-180 hover:bg-sunken">{{ d }}</NuxtLink>
          </li>
        </ul>
      </details>
    </UiDataState>
  </UiCard>
</template>
