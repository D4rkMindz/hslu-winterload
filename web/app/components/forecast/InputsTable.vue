<script setup lang="ts">
const props = defineProps<{ day: string }>()
const { t, locale } = useI18n()
const { downloadCsv } = useChartExport()
const { scenario } = useScenario()
const { data, pending, error } = useForecast(toRef(props, 'day'), scenario)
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
              <th scope="col" class="p-1">{{ t('pages.forecast.inputs.time') }}</th>
              <th scope="col" class="p-1">{{ t('pages.forecast.inputs.status') }}</th>
              <th v-for="c in cols" :key="c" scope="col" class="p-1 font-mono">{{ c }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(h, i) in data.hours" :key="h.time" class="border-t border-line">
              <th scope="row" class="whitespace-nowrap p-1 font-mono font-normal">{{ rows[i]?.time.slice(-5) }}</th>
              <td class="p-1">
                <span v-if="h.skipped" class="inline-flex items-center gap-1 font-medium"><Icon name="lucide:circle-x" size="14" aria-hidden="true" />{{ t('pages.forecast.inputs.skipped') }}</span>
                <span v-else class="inline-flex items-center gap-1"><Icon name="lucide:check" size="14" aria-hidden="true" />{{ t('pages.forecast.inputs.ok') }}</span>
              </td>
              <td v-for="c in cols" :key="c" class="p-1 font-mono">
                <span v-if="h.inputs[c] == null || h.missing.includes(c)" class="inline-flex items-center gap-1 font-medium"><Icon name="lucide:triangle-alert" size="14" aria-hidden="true" />{{ t('pages.forecast.inputs.missing') }}</span>
                <template v-else>{{ h.inputs[c] }}</template>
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
