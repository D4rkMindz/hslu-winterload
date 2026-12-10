<script setup lang="ts">
defineProps<{ label?: string }>()
const { t } = useI18n()
const copied = ref(false)
let timer: ReturnType<typeof setTimeout> | undefined
async function copy() {
  await navigator.clipboard.writeText(window.location.href)
  copied.value = true
  clearTimeout(timer)
  timer = setTimeout(() => { copied.value = false }, 2000)
}
onBeforeUnmount(() => clearTimeout(timer))
</script>

<template>
  <span class="inline-flex items-center gap-2">
    <UiButton variant="secondary" @click="copy">
      <Icon name="lucide:link" size="16" aria-hidden="true" />{{ label ?? t('share.label') }}
    </UiButton>
    <span aria-live="polite" class="text-sm text-muted">{{ copied ? t('share.copied') : '' }}</span>
  </span>
</template>
