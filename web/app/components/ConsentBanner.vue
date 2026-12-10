<script setup lang="ts">
const { t } = useI18n()
const { state, grant, deny } = useConsent()
const enabled = !!useRuntimeConfig().public.gtag?.id
</script>

<template>
  <aside
    v-if="enabled && !state"
    :aria-label="t('consent.title')"
    class="fixed bottom-4 left-4 right-4 z-50 bg-surface p-5 shadow-float sm:left-auto sm:max-w-md"
  >
    <div class="flex flex-col gap-4">
      <p class="text-sm">{{ t('consent.text') }}</p>
      <div class="grid grid-cols-2 gap-1">
        <UiButton variant="secondary" class="w-full" @click="deny">{{ t('consent.decline') }}</UiButton>
        <UiButton variant="secondary" class="w-full" @click="grant">{{ t('consent.accept') }}</UiButton>
      </div>
    </div>
  </aside>
</template>
