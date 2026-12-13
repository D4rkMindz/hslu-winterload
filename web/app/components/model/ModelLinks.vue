<script setup lang="ts">
// modelId: the model that produced the numbers shown next to these links; falls back to the champion.
const props = defineProps<{ modelId?: string | null }>()
const { t } = useI18n()
const { data: model, status } = useFetch<ModelInfo>('/api/model', { server: false, lazy: true })
const loading = computed(() => !props.modelId && (status.value === 'idle' || status.value === 'pending'))
</script>

<template>
  <p class="flex flex-wrap items-center gap-x-4 text-sm text-muted" :aria-busy="loading">
    <span>{{ t('nav.model') }}: <UiSkeleton v-if="loading" inline class="h-4 w-40" /><NuxtLink v-else :to="modelLink()" class="inline-flex min-h-11 items-center font-mono text-[0.8125rem] text-fg underline">{{ modelId ?? model?.model_id ?? '-' }}</NuxtLink></span>
    <a v-if="model" :href="model.links.model" rel="noopener" class="inline-flex min-h-11 items-center text-fg"><span class="link-draw">MLflow<span aria-hidden="true"> ↗</span></span></a>
  </p>
</template>
