<script setup lang="ts">
const { t } = useI18n()
const dark = ref(false)
onMounted(() => { dark.value = document.documentElement.classList.contains('dark') })

function toggle() {
  dark.value = !dark.value
  document.documentElement.classList.toggle('dark', dark.value)
  localStorage.setItem('theme', dark.value ? 'dark' : 'light')
}
</script>

<template>
  <button
    type="button"
    role="switch"
    :aria-checked="dark"
    :aria-label="t('theme.dark')"
    class="inline-flex size-11 items-center justify-center rounded-md hover:bg-surface"
    @click="toggle"
  >
    <Icon :name="dark ? 'lucide:moon' : 'lucide:sun'" size="20" aria-hidden="true" />
  </button>
</template>
