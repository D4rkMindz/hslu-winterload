<script setup lang="ts">
const { t, locale } = useI18n()
const { data, pending, error } = useFetch<Drift>('/api/drift', { query: { days: 90 } })
const latest = computed(() => data.value?.latest ?? null)
const columns = computed(() => [...(latest.value?.columns ?? [])].sort((a, b) => b.score - a.score))
const pct = (v: number) => formatPercent(v, locale.value)
</script>

<template>
  <UiCard :title="t('pages.model.drift.title')">
    <UiDataState :pending="pending" :error="error">
      <UiCallout v-if="!latest">{{ t('pages.model.drift.none') }}</UiCallout>
      <template v-else>
        <p class="mb-2 text-sm text-muted">{{ t('pages.model.drift.run', { time: formatZurichTime(latest.started_at, locale), kind: latest.reference_kind }) }}</p>
        <label :for="'drift-meter'" class="text-sm font-medium">{{ t('pages.model.drift.share') }}: {{ pct(latest.drift_share) }} / {{ t('pages.model.drift.threshold') }}: {{ pct(latest.threshold_share) }}</label>
        <meter id="drift-meter" class="mt-1 block h-4 w-full" min="0" max="1" :high="latest.threshold_share" :value="latest.drift_share" />
        <p class="mt-2 flex flex-wrap items-center gap-3 text-sm">
          <span>{{ t('pages.model.drift.columnsDrifted', { n: latest.drifted_columns }) }}</span>
          <UiBadge :variant="latest.retrain ? 'danger' : 'success'">{{ latest.retrain ? t('pages.model.drift.retrain') : t('pages.model.drift.noRetrain') }}</UiBadge>
        </p>
        <div class="mt-3 overflow-x-auto">
          <table class="w-full text-left text-sm">
            <caption class="sr-only">{{ t('pages.model.drift.columnsTitle') }}</caption>
            <thead><tr><th scope="col" class="p-1">{{ t('pages.model.drift.column') }}</th><th scope="col" class="p-1">{{ t('pages.model.drift.score') }}</th><th scope="col" class="p-1">{{ t('pages.model.drift.method') }}</th><th scope="col" class="p-1">{{ t('pages.model.drift.status') }}</th></tr></thead>
            <tbody>
              <tr v-for="c in columns" :key="c.name" class="border-t border-line">
                <th scope="row" class="p-1 font-mono font-normal">{{ c.name }}</th>
                <td class="p-1 font-mono">{{ c.score.toFixed(3) }}</td>
                <td class="p-1">{{ c.method ?? '-' }}</td>
                <td class="p-1">
                  <span class="inline-flex items-center gap-1 font-medium">
                    <Icon :name="c.drifted ? 'lucide:triangle-alert' : 'lucide:check'" size="14" aria-hidden="true" />{{ c.drifted ? t('pages.model.drift.drifted') : t('pages.model.drift.stable') }}
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="mt-3 flex gap-4 text-sm">
          <a class="underline" :href="latest.run_url" rel="noopener">{{ t('pages.model.drift.runLink') }}</a>
          <a v-if="latest.report_url" class="underline" :href="latest.report_url" rel="noopener">{{ t('pages.model.drift.reportLink') }}</a>
        </p>
      </template>
    </UiDataState>
  </UiCard>
</template>
