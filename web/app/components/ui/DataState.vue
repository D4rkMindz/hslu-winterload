<script setup lang="ts">
// status is useFetch's: 'idle' (client-only fetch not started yet) and 'pending' both mean loading.
const props = defineProps<{ status: string, error?: unknown }>()
const { t } = useI18n()
const loading = computed(() => props.status === 'idle' || props.status === 'pending')
</script>

<template>
  <div>
    <div v-if="loading" role="status" :aria-label="t('state.loading')">
      <UiSkeleton class="h-48 w-full" />
    </div>
    <UiCallout v-else-if="error" variant="warning">{{ t('state.unavailable') }}</UiCallout>
    <slot v-else />
  </div>
</template>
