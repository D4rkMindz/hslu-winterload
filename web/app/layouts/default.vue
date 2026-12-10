<script setup lang="ts">
const { t, locale, setLocale } = useI18n()
const { reset } = useConsent()
const route = useRoute()
const menuOpen = ref(false)
const nav = [
  { to: '/', key: 'home' }, { to: '/overview', key: 'overview' }, { to: '/forecast', key: 'forecast' },
  { to: '/model', key: 'model' }, { to: '/runs', key: 'runs' },
  { to: '/projects', key: 'projects' },
]
// Which date-context keys each page understands; carried across nav links.
const CTX: Record<string, string[]> = { '/overview': ['start', 'end'], '/runs': ['start', 'end'], '/forecast': ['day'] }
const navTo = (to: string) => {
  const query = Object.fromEntries((CTX[to] ?? []).flatMap(k => (typeof route.query[k] === 'string' ? [[k, route.query[k]]] : [])))
  return { path: to, query }
}
watch(() => route.fullPath, () => { menuOpen.value = false })
</script>

<template>
  <div class="flex min-h-screen flex-col bg-bg text-fg">
    <a href="#main" class="sr-only z-[60] bg-primary px-4 py-2 text-primary-fg focus:not-sr-only focus:fixed focus:left-2 focus:top-2">
      {{ t('nav.skip') }}
    </a>
    <header class="sticky top-0 z-40 border-b border-line bg-bg">
      <div class="container-x flex min-h-16 flex-wrap items-center justify-between gap-x-4">
        <NuxtLink to="/" class="group inline-flex min-h-11 items-center gap-3 font-medium tracking-tight"><span class="grid size-8 place-items-center bg-fg text-xs font-semibold tracking-tight text-bg transition-colors duration-180 group-hover:bg-primary group-hover:text-primary-fg" aria-hidden="true">WL</span>winterload</NuxtLink>
        <button
          type="button"
          class="inline-flex size-11 items-center justify-center hover:bg-surface md:hidden"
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
                <NuxtLink :to="navTo(n.to)" class="flex min-h-11 items-center px-4 text-sm text-muted transition-colors duration-180 hover:text-fg max-md:min-h-14 max-md:border-b max-md:border-line max-md:px-0 max-md:text-lead aria-[current=page]:text-fg aria-[current=page]:underline aria-[current=page]:decoration-primary aria-[current=page]:decoration-2 aria-[current=page]:underline-offset-[0.45em]">
                  {{ t(`nav.${n.key}`) }}
                </NuxtLink>
              </li>
            </ul>
          </nav>
          <div class="flex items-center gap-1 md:border-l md:border-line md:pl-3" role="group" :aria-label="t('nav.language')">
            <button
              v-for="l in ['en', 'de']"
              :key="l"
              type="button"
              :lang="l"
              :aria-pressed="locale === l"
              class="min-h-11 min-w-11 px-2 text-sm transition-colors duration-180"
              :class="locale === l ? 'text-fg underline decoration-primary decoration-2 underline-offset-[0.45em]' : 'text-muted hover:text-fg'"
              @click="setLocale(l as 'en' | 'de')"
            >
              {{ l.toUpperCase() }}
            </button>
          </div>
          <UiThemeToggle class="md:border-l md:border-line" />
        </div>
      </div>
    </header>
    <main id="main" tabindex="-1" class="container-x flex-1 py-10 md:py-14">
      <slot />
    </main>
    <footer class="bg-surface">
      <div class="container-x flex flex-wrap items-center gap-x-8 gap-y-1 py-8 text-sm text-muted">
        <a class="inline-flex min-h-11 items-center transition-colors duration-180 hover:text-fg" href="https://mlflow.darker.dev" rel="noopener"><span class="link-draw">MLflow<span aria-hidden="true"> ↗</span></span></a>
        <a class="inline-flex min-h-11 items-center transition-colors duration-180 hover:text-fg" href="https://github.com/D4rkMindz/hslu-winterload" rel="noopener"><span class="link-draw">{{ t('footer.repo') }}<span aria-hidden="true"> ↗</span></span></a>
        <NuxtLink to="/projects" class="inline-flex min-h-11 items-center transition-colors duration-180 hover:text-fg"><span class="link-draw">{{ t('nav.projects') }}</span></NuxtLink>
        <button type="button" class="min-h-11 transition-colors duration-180 hover:text-fg" @click="reset"><span class="link-draw">{{ t('consent.settings') }}</span></button>
      </div>
    </footer>
    <ConsentBanner />
  </div>
</template>
