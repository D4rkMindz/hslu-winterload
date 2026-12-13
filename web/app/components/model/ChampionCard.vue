<script setup lang="ts">
const { t, locale } = useI18n()
const { data, status, error } = useFetch<ModelInfo>('/api/model', { server: false, lazy: true })
</script>

<template>
  <UiCard :title="t('pages.model.champion.title')">
    <UiDataState :status="status" :error="error">
      <dl v-if="data" class="grid grid-cols-[max-content_1fr] gap-x-6 border-t border-line text-sm [&>*]:border-b [&>*]:border-line [&>*]:py-2">
        <dt class="text-muted">{{ t('pages.model.champion.version') }}</dt>
        <dd class="font-mono text-[0.8125rem]">{{ data.registered_model }} v{{ data.version }} ({{ data.alias }})</dd>
        <dt class="text-muted">{{ t('pages.model.champion.modelId') }}</dt>
        <dd class="break-all font-mono text-[0.8125rem]">{{ data.model_id }}</dd>
        <dt class="text-muted">{{ t('pages.model.champion.holdout') }}</dt>
        <dd>{{ formatPercent(data.tags.holdout_mape, locale, 2) }}</dd>
        <dt class="text-muted">{{ t('pages.model.champion.promoted') }}</dt>
        <dd>{{ formatZurichTime(data.tags.promoted_at, locale) }}</dd>
        <dt class="text-muted">{{ t('pages.model.champion.trainingEnd') }}</dt>
        <dd>
          {{ data.tags.training_end ?? '-' }}
          <span v-if="data.tags.training_end_source" class="text-muted">({{ t(`pages.forecast.chart.source.${data.tags.training_end_source}`) }})</span>
        </dd>
        <dt class="text-muted">{{ t('pages.model.champion.created') }}</dt>
        <dd>{{ formatZurichTime(data.created_at, locale) }}</dd>
        <dt class="text-muted">{{ t('pages.model.champion.links') }}</dt>
        <dd class="flex gap-4">
          <a class="inline-flex min-h-11 items-center underline" :href="data.links.model" rel="noopener">{{ t('pages.model.champion.registry') }}</a>
          <a class="inline-flex min-h-11 items-center underline" :href="data.links.mlflow" rel="noopener">MLflow</a>
        </dd>
      </dl>
      <div v-if="data" class="mt-4 flex flex-wrap gap-3">
        <NuxtLink :to="forecastLink(zurichDay(1))" class="group inline-flex min-h-12 items-center gap-3 bg-surface px-6 py-3.5 text-[0.9375rem] font-medium transition-colors duration-180 hover:bg-sunken">{{ t('pages.model.champion.tomorrow') }}<span aria-hidden="true" class="transition-transform duration-320 ease-out-expo group-hover:translate-x-1">→</span></NuxtLink>
        <NuxtLink :to="overviewLink(zurichDay(-29) < FIRST_OVERVIEW_DAY ? FIRST_OVERVIEW_DAY : zurichDay(-29), zurichDay(), ['champion', 'baseline'])" class="group inline-flex min-h-12 items-center gap-3 bg-surface px-6 py-3.5 text-[0.9375rem] font-medium transition-colors duration-180 hover:bg-sunken">{{ t('pages.model.champion.compare') }}<span aria-hidden="true" class="transition-transform duration-320 ease-out-expo group-hover:translate-x-1">→</span></NuxtLink>
      </div>
    </UiDataState>
  </UiCard>
</template>
