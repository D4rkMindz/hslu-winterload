<script setup lang="ts">
const { locale } = useI18n()
// Runs before paint: stored theme, else the system preference.
useHead({
  htmlAttrs: { lang: () => locale.value },
  script: [{
    tagPosition: 'head',
    innerHTML: "try{var t=localStorage.theme;if(t==='dark'||(!t&&matchMedia('(prefers-color-scheme: dark)').matches))document.documentElement.classList.add('dark')}catch(e){}",
  }],
})
</script>

<template>
  <NuxtLayout>
    <NuxtPage />
  </NuxtLayout>
</template>
