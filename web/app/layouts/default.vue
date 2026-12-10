<script setup lang="ts">
const { t, locale, setLocale } = useI18n()
const { reset } = useConsent()
const route = useRoute()
const menuOpen = ref(false)
const nav = [
  { to: '/', key: 'home' }, { to: '/overview', key: 'overview' }, { to: '/forecast', key: 'forecast' },
  { to: '/model', key: 'model' }, { to: '/runs', key: 'runs' },
]
watch(() => route.fullPath, () => { menuOpen.value = false })
</script>

<template>
  <div class="flex min-h-screen flex-col bg-bg text-fg">
    <a href="#main" class="sr-only z-[60] rounded bg-primary px-4 py-2 text-primary-fg focus:not-sr-only focus:fixed focus:left-2 focus:top-2">
      {{ t('nav.skip') }}
    </a>
    <header class="border-b border-line">
      <div class="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-2">
        <NuxtLink to="/" class="rounded text-lg font-bold">winterload</NuxtLink>
        <button
          type="button"
          class="inline-flex size-11 items-center justify-center rounded-md hover:bg-surface md:hidden"
          :aria-expanded="menuOpen"
          aria-controls="main-nav"
          :aria-label="t('nav.menu')"
          @click="menuOpen = !menuOpen"
          @keydown.esc="menuOpen = false"
        >
          <Icon :name="menuOpen ? 'lucide:x' : 'lucide:menu'" size="22" aria-hidden="true" />
        </button>
        <div id="main-nav" class="w-full flex-col gap-2 md:flex md:w-auto md:flex-row md:items-center" :class="menuOpen ? 'flex' : 'hidden'" @keydown.esc="menuOpen = false">
          <nav :aria-label="t('nav.label')">
            <ul class="flex flex-col md:flex-row md:gap-1">
              <li v-for="n in nav" :key="n.to">
                <NuxtLink :to="n.to" class="flex min-h-11 items-center rounded-md px-3 hover:bg-surface aria-[current=page]:font-bold aria-[current=page]:underline">
                  {{ t(`nav.${n.key}`) }}
                </NuxtLink>
              </li>
            </ul>
          </nav>
          <div class="flex items-center gap-1" role="group" :aria-label="t('nav.language')">
            <button
              v-for="l in ['en', 'de']"
              :key="l"
              type="button"
              :lang="l"
              :aria-pressed="locale === l"
              class="min-h-11 min-w-11 rounded-md px-2 text-sm font-medium"
              :class="locale === l ? 'bg-primary text-primary-fg' : 'hover:bg-surface'"
              @click="setLocale(l as 'en' | 'de')"
            >
              {{ l.toUpperCase() }}
            </button>
          </div>
          <UiThemeToggle />
        </div>
      </div>
    </header>
    <main id="main" tabindex="-1" class="mx-auto w-full max-w-6xl flex-1 px-4 py-6">
      <slot />
    </main>
    <footer class="border-t border-line">
      <div class="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-1 px-4 py-4 text-sm text-muted">
        <a class="inline-flex min-h-11 items-center underline" href="https://mlflow.darker.dev" rel="noopener">MLflow</a>
        <a class="inline-flex min-h-11 items-center underline" href="https://github.com/D4rkMindz/hslu-winterload" rel="noopener">{{ t('footer.repo') }}</a>
        <button type="button" class="min-h-11 underline" @click="reset">{{ t('consent.settings') }}</button>
      </div>
    </footer>
    <ConsentBanner />
  </div>
</template>
