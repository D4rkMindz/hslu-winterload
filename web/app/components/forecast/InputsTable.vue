<script setup lang="ts">
const props = defineProps<{ day: string }>()
const { t, locale } = useI18n()
const { downloadCsv } = useChartExport()
const { scenario } = useScenario()
const { data, pending, error } = useForecast(toRef(props, 'day'), scenario)
const highlight = useState<string | null>('forecast-hour', () => null)
watch(highlight, async (time) => {
  if (!time) return
  await nextTick()
  const el = document.querySelector(`[data-hour="${time}"]`)
  el?.scrollIntoView({ block: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
})
const cols = ['temperature_2m', 'cloud_cover', 'shortwave_radiation', 'holiday_share_ch', 'hour', 'day_of_week', 'month', 'is_weekend', 'load_lag_48h', 'load_lag_72h', 'load_lag_168h'] as const
const rows = computed(() => (data.value?.hours ?? []).map(h => ({
  time: formatZurichTime(h.time, locale.value), status: h.skipped ? 'skipped' : 'ok', missing: h.missing.join(' '), ...h.inputs,
})))
</script>

<template>
  <UiCard :title="t('pages.forecast.inputs.title')">
    <UiDataState :pending="pending" :error="error">
      <div v-if="data" class="overflow-x-auto">
        <table class="w-full text-left text-sm">
          <caption class="sr-only">{{ t('pages.forecast.inputs.title') }}</caption>
          <thead>
            <tr>
              <th scope="col" class="py-2 pr-4">{{ t('pages.forecast.inputs.time') }}</th>
              <th scope="col" class="py-2 pr-4">{{ t('pages.forecast.inputs.status') }}</th>
              <th v-for="c in cols" :key="c" scope="col" class="py-2 pr-4 font-mono text-[0.8125rem]">{{ c }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(h, i) in data.hours" :key="h.time" :data-hour="h.time" :class="{ 'bg-band font-semibold': highlight === h.time }" :aria-current="highlight === h.time ? 'true' : undefined">
              <th scope="row" class="whitespace-nowrap py-2 pr-4 tabular-nums">{{ rows[i]?.time.slice(-5) }}</th>
              <td class="py-2 pr-4">
                <span v-if="h.skipped" class="inline-flex items-center gap-1 font-medium"><Icon name="lucide:circle-x" size="14" aria-hidden="true" />{{ t('pages.forecast.inputs.skipped') }}</span>
                <span v-else class="inline-flex items-center gap-1"><Icon name="lucide:check" size="14" aria-hidden="true" />{{ t('pages.forecast.inputs.ok') }}</span>
              </td>
              <td v-for="c in cols" :key="c" class="py-2 pr-4">
                <span v-if="h.inputs[c] == null || h.missing.includes(c)" class="inline-flex items-center gap-1 font-medium"><Icon name="lucide:triangle-alert" size="14" aria-hidden="true" />{{ t('pages.forecast.inputs.missing') }}</span>
                <template v-else>{{ typeof h.inputs[c] === 'number' ? Math.round(h.inputs[c] * 10) / 10 : h.inputs[c] }}</template>
              </td>
            </tr>
          </tbody>
        </table>
        <UiButton class="mt-3" variant="secondary" size="sm" @click="downloadCsv(`winterload-inputs-${props.day}.csv`, rows, ['time', 'status', 'missing', ...cols])">
          <Icon name="lucide:download" size="16" aria-hidden="true" />{{ t('chart.downloadCsv') }}
        </UiButton>
      </div>
    </UiDataState>
  </UiCard>
</template>
