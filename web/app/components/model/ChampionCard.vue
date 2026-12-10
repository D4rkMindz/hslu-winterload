<script setup lang="ts">
const { t, locale } = useI18n()
const { data, pending, error } = useFetch<ModelInfo>('/api/model')
</script>

<template>
  <UiCard :title="t('pages.model.champion.title')">
    <UiDataState :pending="pending" :error="error">
      <dl v-if="data" class="grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1 text-sm">
        <dt>{{ t('pages.model.champion.version') }}</dt>
        <dd class="font-mono">{{ data.registered_model }} v{{ data.version }} ({{ data.alias }})</dd>
        <dt>{{ t('pages.model.champion.modelId') }}</dt>
        <dd class="break-all font-mono">{{ data.model_id }}</dd>
        <dt>{{ t('pages.model.champion.holdout') }}</dt>
        <dd class="font-mono">{{ formatPercent(data.tags.holdout_mape, locale, 2) }}</dd>
        <dt>{{ t('pages.model.champion.promoted') }}</dt>
        <dd class="font-mono">{{ formatZurichTime(data.tags.promoted_at, locale) }}</dd>
        <dt>{{ t('pages.model.champion.trainingEnd') }}</dt>
        <dd class="font-mono">
          {{ data.tags.training_end ?? '-' }}
          <span v-if="data.tags.training_end_source" class="font-sans text-muted">({{ t(`pages.forecast.chart.source.${data.tags.training_end_source}`) }})</span>
        </dd>
        <dt>{{ t('pages.model.champion.created') }}</dt>
        <dd class="font-mono">{{ formatZurichTime(data.created_at, locale) }}</dd>
        <dt>{{ t('pages.model.champion.links') }}</dt>
        <dd class="flex gap-4">
          <a class="underline" :href="data.links.model" rel="noopener">{{ t('pages.model.champion.registry') }}</a>
          <a class="underline" :href="data.links.mlflow" rel="noopener">MLflow</a>
        </dd>
      </dl>
    </UiDataState>
  </UiCard>
</template>
