<script setup lang="ts">
defineProps<{ pending?: boolean; error?: unknown }>()
const { t } = useI18n()
</script>

<template>
  <div>
    <div v-if="pending" role="status" :aria-label="t('state.loading')">
      <UiSkeleton class="h-48 w-full" />
    </div>
    <UiCallout v-else-if="error" variant="warning">{{ t('state.unavailable') }}</UiCallout>
    <slot v-else />
  </div>
</template>
