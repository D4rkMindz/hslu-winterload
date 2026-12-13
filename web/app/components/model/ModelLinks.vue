<script setup lang="ts">
// modelId: the model that produced the numbers shown next to these links; falls back to the champion.
defineProps<{ modelId?: string | null }>()
const { t } = useI18n()
const { data: model } = useFetch<ModelInfo>('/api/model', { lazy: true })
</script>

<template>
  <p class="flex flex-wrap items-center gap-x-4 text-sm text-muted">
    <span>{{ t('nav.model') }}: <NuxtLink :to="modelLink()" class="inline-flex min-h-11 items-center font-mono text-[0.8125rem] text-fg underline">{{ modelId ?? model?.model_id ?? '-' }}</NuxtLink></span>
    <a v-if="model" :href="model.links.model" rel="noopener" class="inline-flex min-h-11 items-center text-fg"><span class="link-draw">MLflow<span aria-hidden="true"> ↗</span></span></a>
  </p>
</template>
