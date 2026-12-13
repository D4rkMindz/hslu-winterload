<script setup lang="ts">
const { t, locale } = useI18n()
const { data, status, error } = useFetch<OverviewKpis>('/api/overview/kpis', { server: false, lazy: true })
const roles = ['champion', 'challenger', 'baseline'] as const
</script>

<template>
  <UiCard :title="t('pages.overview.kpi.title')">
    <UiDataState :status="status" :error="error">
      <template v-if="data">
        <p class="mb-4 text-sm text-muted">{{ t('pages.overview.kpi.window', { start: data.window.start, end: data.window.end, hours: data.mape_7d.hours }) }}</p>
        <dl class="flex flex-wrap gap-x-10 gap-y-4">
          <NuxtLink v-for="r in roles" :key="r" :to="modelLink()" class="group block min-h-11">
            <dt class="text-sm text-muted">{{ t('pages.overview.kpi.mape', { model: t(`pages.roles.${r}`) }) }}</dt>
            <dd class="text-h2 tabular-nums transition-colors duration-180 group-hover:text-accent-text">{{ formatPercent(data.mape_7d[r], locale) }}</dd>
          </NuxtLink>
        </dl>
        <h3 class="mb-2 mt-8 font-semibold">{{ t('pages.overview.kpi.freshness') }}</h3>
        <dl class="grid grid-cols-[max-content_1fr] gap-x-6 border-t border-line text-sm [&>*]:border-b [&>*]:border-line [&>*]:py-2">
          <dt class="text-muted">{{ t('pages.overview.kpi.newestLoad') }}</dt>
          <dd>{{ formatZurichTime(data.freshness.newest_load_hour, locale) }}</dd>
          <dt class="text-muted">{{ t('pages.overview.kpi.championId') }}</dt>
          <dd class="break-all font-mono text-[0.8125rem]">
            <NuxtLink v-if="data.freshness.champion_model_id" :to="modelLink()" class="underline underline-offset-2">{{ data.freshness.champion_model_id }}</NuxtLink>
            <template v-else>-</template>
          </dd>
          <dt class="text-muted">{{ t('pages.overview.kpi.lastRun') }}</dt>
          <dd>
            <NuxtLink :to="runsLink(data.window.start, data.window.end)" class="underline underline-offset-2">{{ formatZurichTime(data.freshness.last_run?.completed_at, locale) }}</NuxtLink>
          </dd>
          <dt class="text-muted">{{ t('pages.overview.kpi.skipped') }}</dt>
          <dd>{{ data.freshness.last_run ? data.freshness.last_run.skipped_hours.length : '-' }}</dd>
        </dl>
        <p v-if="data.freshness.last_run?.skipped_hours.length" class="mt-1 text-sm">
          <Icon name="lucide:triangle-alert" size="16" aria-hidden="true" />
          {{ data.freshness.last_run.skipped_hours.map(h => formatZurichTime(h, locale)).join(', ') }}
        </p>
      </template>
    </UiDataState>
  </UiCard>
</template>
