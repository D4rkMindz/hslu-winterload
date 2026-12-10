import tailwindcss from '@tailwindcss/vite'

export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  devtools: { enabled: false },
  modules: ['@nuxt/eslint', '@nuxtjs/i18n', 'nuxt-gtag', '@nuxt/icon'],
  css: ['~/assets/css/main.css'],
  vite: { plugins: [tailwindcss()] },
  app: { head: { charset: 'utf-8', viewport: 'width=device-width, initial-scale=1' } },
  runtimeConfig: {
    // private; env NUXT_API_BASE
    apiBase: 'http://api:8000',
  },
  nitro: { preset: 'node-server' },
  icon: { serverBundle: 'local' },
  i18n: {
    strategy: 'no_prefix',
    defaultLocale: 'en',
    langDir: 'locales',
    locales: [
      { code: 'en', name: 'English', language: 'en', files: ['en/common.json', 'en/pages.json', 'en/story.json'] },
      { code: 'de', name: 'Deutsch', language: 'de', files: ['de/common.json', 'de/pages.json', 'de/story.json'] },
    ],
    detectBrowserLanguage: {
      useCookie: true,
      cookieKey: 'winterload_lang',
      fallbackLocale: 'en',
      redirectOn: 'root',
    },
  },
  gtag: {
    // empty id: NUXT_PUBLIC_GTAG_ID fills it at runtime; no id = no tracking
    id: '',
    initMode: 'manual',
  },
})
