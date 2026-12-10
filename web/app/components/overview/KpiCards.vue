<script setup lang="ts">
const { t, locale } = useI18n()
const { data, pending, error } = useFetch<OverviewKpis>('/api/overview/kpis')
const roles = ['champion', 'challenger', 'baseline'] as const
</script>

<template>
  <UiCard :title="t('pages.overview.kpi.title')">
    <UiDataState :pending="pending" :error="error">
      <template v-if="data">
        <p class="mb-2 text-sm text-muted">{{ t('pages.overview.kpi.window', { start: data.window.start, end: data.window.end, hours: data.mape_7d.hours }) }}</p>
        <dl class="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div v-for="r in roles" :key="r" class="rounded-md border border-line p-3">
            <dt class="text-sm">{{ t('pages.overview.kpi.mape', { model: t(`pages.roles.${r}`) }) }}</dt>
            <dd class="font-mono text-2xl font-semibold">{{ formatPercent(data.mape_7d[r], locale) }}</dd>
          </div>
        </dl>
        <h3 class="mb-1 mt-4 font-semibold">{{ t('pages.overview.kpi.freshness') }}</h3>
        <dl class="grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1 text-sm">
          <dt>{{ t('pages.overview.kpi.newestLoad') }}</dt>
          <dd class="font-mono">{{ formatZurichTime(data.freshness.newest_load_hour, locale) }}</dd>
          <dt>{{ t('pages.overview.kpi.championId') }}</dt>
          <dd class="break-all font-mono">{{ data.freshness.champion_model_id ?? '-' }}</dd>
          <dt>{{ t('pages.overview.kpi.lastRun') }}</dt>
          <dd class="font-mono">{{ formatZurichTime(data.freshness.last_run?.completed_at, locale) }}</dd>
          <dt>{{ t('pages.overview.kpi.skipped') }}</dt>
          <dd class="font-mono">{{ data.freshness.last_run ? data.freshness.last_run.skipped_hours.length : '-' }}</dd>
        </dl>
        <p v-if="data.freshness.last_run?.skipped_hours.length" class="mt-1 text-sm">
          <Icon name="lucide:triangle-alert" size="16" aria-hidden="true" />
          {{ data.freshness.last_run.skipped_hours.map(h => formatZurichTime(h, locale)).join(', ') }}
        </p>
      </template>
    </UiDataState>
  </UiCard>
</template>
