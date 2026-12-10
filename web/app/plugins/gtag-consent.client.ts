// No ID or no consent: no script, no request. Consent withdrawn after init: stop sending data (until the next full load).
export default defineNuxtPlugin(() => {
  const id = useRuntimeConfig().public.gtag?.id
  if (!id) return
  const { state } = useConsent()
  const { initialize, disableAnalytics, enableAnalytics } = useGtag()
  let started = false
  watch(state, (s) => {
    if (s === 'granted') {
      if (started) enableAnalytics()
      else { initialize(); started = true }
    }
    else if (started) disableAnalytics()
  }, { immediate: true })
})
