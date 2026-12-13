<script setup lang="ts">
const { t, locale } = useI18n()
const day = zurichDay(1)
const { data, status, error } = useFetch<OverviewWeather>('/api/overview/weather', { query: { day }, server: false, lazy: true })
const cols = [
  { key: 'temperature_2m', unit: '°C' },
  { key: 'cloud_cover', unit: '%' },
  { key: 'shortwave_radiation', unit: 'W/m²' },
] as const
const rows = computed(() => (data.value?.points ?? []).map(p => ({ ...p, time: formatZurichTime(p.time, locale.value) })))
const option = (key: typeof cols[number]['key'], unit: string) => ({
  xAxis: { type: 'category', data: rows.value.map(r => r.time.slice(-5)) },
  yAxis: { type: 'value', name: unit, scale: true },
  legend: { show: false },
  toolbox: { show: false },
  dataZoom: [],
  grid: { left: 56, right: 12, top: 28, bottom: 24 },
  series: [{ name: t(`pages.overview.weather.${key}`), type: 'line', showSymbol: false, color: seriesColor('--data'), data: rows.value.map(r => r[key]) }],
})
</script>

<template>
  <UiCard :title="t('pages.overview.weather.title', { day })">
    <UiDataState :status="status" :error="error">
      <div class="grid gap-4 md:grid-cols-3">
        <div v-for="c in cols" :key="c.key">
          <h3 class="font-semibold">{{ t(`pages.overview.weather.${c.key}`) }} ({{ c.unit }})</h3>
          <ChartBaseChart
            :option="option(c.key, c.unit)" :rows="rows" :columns="['time', c.key]" height="10rem"
            :aria-label="t('pages.overview.weather.aria', { name: t(`pages.overview.weather.${c.key}`), day })" :filename="`winterload-${c.key}-${day}.csv`"
          />
        </div>
      </div>
    </UiDataState>
    <NuxtLink :to="{ ...forecastLink(day), hash: '#scenario' }" class="mt-3 inline-flex min-h-11 items-center font-medium text-accent-text underline underline-offset-2">
      {{ t('pages.overview.weather.play') }}
    </NuxtLink>
  </UiCard>
</template>
