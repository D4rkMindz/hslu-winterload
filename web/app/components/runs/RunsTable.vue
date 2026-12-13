<script setup lang="ts">
const props = defineProps<{ start: string, end: string }>()
const { t, locale } = useI18n()
const { downloadCsv } = useChartExport()
const type = useQueryState('type', 'all')
const options = computed(() => ['all', 'scheduled', 'manual'].map(v => ({ value: v, label: t(`pages.runs.types.${v}`) })))
const query = computed(() => ({ start: props.start, end: props.end, run_type: type.value }))
const { data, status, error } = useFetch<Runs>('/api/runs', { query, server: false, lazy: true })
const copied = ref('')
async function copy(id: string) {
  try {
    await navigator.clipboard.writeText(id)
    copied.value = id
  }
  catch { copied.value = '' }
}
const rows = computed(() => (data.value?.runs ?? []).map(r => ({
  started_at: formatZurichTime(r.started_at, locale.value), completed_at: formatZurichTime(r.completed_at, locale.value), target_day: r.target_day,
  run_type: r.run_type, champion: r.rows_written.champion, challenger: r.rows_written.challenger, baseline: r.rows_written.baseline,
  skipped_hours: r.skipped_hours, kestra_execution_id: r.kestra_execution_id ?? '',
})))
const cols = ['started_at', 'completed_at', 'target_day', 'run_type', 'champion', 'challenger', 'baseline', 'skipped_hours', 'kestra_execution_id']
</script>

<template>
  <UiCard :title="t('pages.runs.table.title')">
    <UiSelect v-model="type" :label="t('pages.runs.type')" :options="options" class="mb-3 max-w-xs" />
    <UiDataState :status="status" :error="error">
      <UiCallout v-if="!data?.runs.length">{{ t('pages.runs.none') }}</UiCallout>
      <div v-else class="overflow-x-auto">
        <table class="w-full text-left text-sm">
          <caption class="sr-only">{{ t('pages.runs.table.title') }}</caption>
          <thead>
            <tr>
              <th v-for="c in ['started', 'completed', 'target', 'type', 'rows', 'skipped', 'kestra']" :key="c" scope="col" class="py-2 pr-4">{{ t(`pages.runs.table.${c}`) }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(r, i) in data.runs" :key="r.id">
              <td class="whitespace-nowrap py-2 pr-4">{{ rows[i]?.started_at }}</td>
              <td class="whitespace-nowrap py-2 pr-4">{{ rows[i]?.completed_at }}</td>
              <td class="whitespace-nowrap py-2 pr-4">
                <NuxtLink v-if="!forecastDayError(r.target_day, zurichDay())" :to="forecastLink(r.target_day)" class="inline-flex min-h-11 items-center underline">{{ r.target_day }}</NuxtLink>
                <template v-else>{{ r.target_day }}</template>
              </td>
              <td class="py-2 pr-4"><UiBadge :variant="r.run_type === 'manual' ? 'warning' : 'neutral'">{{ t(`pages.runs.types.${r.run_type}`) }}</UiBadge></td>
              <td class="whitespace-nowrap py-2 pr-4" :title="t('pages.runs.rowsTitle')">{{ r.rows_written.champion }} / {{ r.rows_written.challenger }} / {{ r.rows_written.baseline }}</td>
              <td class="py-2 pr-4">
                <UiBadge v-if="r.skipped_hours > 0" variant="warning">{{ t('pages.runs.skippedBadge', { n: r.skipped_hours }) }}</UiBadge>
                <template v-else>0</template>
              </td>
              <td class="py-2 pr-4">
                <span v-if="r.kestra_execution_id" class="inline-flex items-center gap-1">
                  <span class="break-all font-mono text-[0.8125rem]">{{ r.kestra_execution_id }}</span>
                  <UiButton variant="ghost" size="sm" :aria-label="t('pages.runs.copy', { id: r.kestra_execution_id })" @click="copy(r.kestra_execution_id)">
                    <Icon :name="copied === r.kestra_execution_id ? 'lucide:check' : 'lucide:copy'" size="16" aria-hidden="true" />
                  </UiButton>
                </span>
                <span v-else>-</span>
              </td>
            </tr>
          </tbody>
        </table>
        <p class="sr-only" role="status">{{ copied ? t('pages.runs.copied') : '' }}</p>
        <UiButton class="mt-3" variant="secondary" size="sm" @click="downloadCsv('winterload-runs.csv', rows, cols)">
          <Icon name="lucide:download" size="16" aria-hidden="true" />{{ t('chart.downloadCsv') }}
        </UiButton>
      </div>
    </UiDataState>
  </UiCard>
</template>
