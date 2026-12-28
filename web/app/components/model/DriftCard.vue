<script setup lang="ts">
import dayjs from 'dayjs'

const { t, locale } = useI18n()
const route = useRoute()
const daysQ = Number(route.query.days)
const { data, status, error } = useFetch<Drift>('/api/drift', { query: { days: [30, 90, 365].includes(daysQ) ? daysQ : 90 }, server: false, lazy: true })
// Weather columns link to the 7 days before the drift run.
const weatherLink = (name: string) => {
  if (!latest.value || !/temperature|cloud|radiation/.test(name)) return null
  const d = dayjs(latest.value.started_at).tz('Europe/Zurich')
  const start = d.subtract(7, 'day').format('YYYY-MM-DD')
  const end = d.subtract(1, 'day').format('YYYY-MM-DD')
  return rangeError(start < FIRST_OVERVIEW_DAY ? FIRST_OVERVIEW_DAY : start, end) ? null : overviewLink(start < FIRST_OVERVIEW_DAY ? FIRST_OVERVIEW_DAY : start, end)
}
const latest = computed(() => data.value?.latest ?? null)
const columns = computed(() => [...(latest.value?.columns ?? [])].sort((a, b) => b.score - a.score))
const pct = (v: number) => formatPercent(v, locale.value)
</script>

<template>
  <UiCard :title="t('pages.model.drift.title')">
    <UiDataState :status="status" :error="error">
      <UiCallout v-if="!latest">{{ t('pages.model.drift.none') }}</UiCallout>
      <template v-else>
        <p class="mb-2 text-sm text-muted">{{ t('pages.model.drift.run', { time: formatZurichTime(latest.started_at, locale), kind: latest.reference_kind }) }}</p>
        <label :for="'drift-meter'" class="text-sm font-medium">{{ t('pages.model.drift.share') }}: {{ pct(latest.drift_share) }} / {{ t('pages.model.drift.threshold') }}: {{ pct(latest.threshold_share) }}</label>
        <meter id="drift-meter" class="mt-1 block h-4 w-full" min="0" max="1" :high="latest.threshold_share" :value="latest.drift_share" />
        <p class="mt-2 flex flex-wrap items-center gap-3 text-sm">
          <span>{{ t('pages.model.drift.columnsDrifted', { n: latest.drifted_columns }) }}</span>
          <UiBadge v-if="!latest.retrain" variant="success">{{ t('pages.model.drift.noRetrain') }}</UiBadge>
          <UiBadge v-else-if="latest.retrain_run" variant="warning">{{ t('pages.model.drift.retrainRan') }}: {{ t(latest.retrain_run.promoted ? 'pages.model.drift.promoted' : 'pages.model.drift.kept') }}</UiBadge>
          <UiBadge v-else variant="danger">{{ t('pages.model.drift.retrainSkipped') }}</UiBadge>
        </p>
        <div class="mt-3 overflow-x-auto">
          <table class="w-full text-left text-sm">
            <caption class="sr-only">{{ t('pages.model.drift.columnsTitle') }}</caption>
            <thead><tr><th scope="col" class="py-2 pr-4">{{ t('pages.model.drift.column') }}</th><th scope="col" class="py-2 pr-4">{{ t('pages.model.drift.score') }}</th><th scope="col" class="py-2 pr-4">{{ t('pages.model.drift.method') }}</th><th scope="col" class="py-2 pr-4">{{ t('pages.model.drift.status') }}</th></tr></thead>
            <tbody>
              <tr v-for="c in columns" :key="c.name">
                <th scope="row" class="py-2 pr-4 font-mono text-[0.8125rem]">
                  <NuxtLink v-if="weatherLink(c.name)" :to="weatherLink(c.name)!" class="inline-flex min-h-11 items-center underline">{{ c.name }}</NuxtLink>
                  <template v-else>{{ c.name }}</template>
                </th>
                <td class="py-2 pr-4">{{ c.score.toFixed(3) }}</td>
                <td class="py-2 pr-4">{{ c.method ?? '-' }}</td>
                <td class="py-2 pr-4">
                  <UiBadge v-if="c.drifted" variant="danger"><Icon name="lucide:triangle-alert" size="14" aria-hidden="true" class="mr-1" />{{ t('pages.model.drift.drifted') }}</UiBadge>
                  <span v-else class="inline-flex items-center gap-1 font-medium">
                    <Icon :name="c.drifted ? 'lucide:triangle-alert' : 'lucide:check'" size="14" aria-hidden="true" />{{ c.drifted ? t('pages.model.drift.drifted') : t('pages.model.drift.stable') }}
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="mt-3 flex gap-4 text-sm">
          <a class="underline" :href="latest.run_url" rel="noopener">{{ t('pages.model.drift.runLink') }}</a>
          <a v-if="latest.retrain_run" class="underline" :href="latest.retrain_run.run_url" rel="noopener">{{ t('pages.model.drift.retrainLink') }}</a>
          <a v-if="latest.report_url" class="underline" :href="latest.report_url" rel="noopener">{{ t('pages.model.drift.reportLink') }}</a>
        </p>
      </template>
    </UiDataState>
  </UiCard>
</template>
