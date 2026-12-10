<script setup lang="ts">
const { t } = useI18n()
const { state, grant, deny } = useConsent()
const enabled = !!useRuntimeConfig().public.gtag?.id
</script>

<template>
  <aside
    v-if="enabled && !state"
    :aria-label="t('consent.title')"
    class="fixed inset-x-0 bottom-0 z-50 border-t border-line bg-bg p-4 shadow-lg"
  >
    <div class="mx-auto flex max-w-5xl flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <p class="text-sm">{{ t('consent.text') }}</p>
      <div class="flex gap-3">
        <UiButton variant="secondary" @click="deny">{{ t('consent.decline') }}</UiButton>
        <UiButton variant="secondary" @click="grant">{{ t('consent.accept') }}</UiButton>
      </div>
    </div>
  </aside>
</template>
