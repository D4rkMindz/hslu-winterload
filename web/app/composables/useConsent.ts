export type ConsentState = 'granted' | 'denied' | null

export function useConsent() {
  const state = useCookie<ConsentState>('winterload_consent', {
    maxAge: 60 * 60 * 24 * 365,
    sameSite: 'lax',
    default: () => null,
  })
  return {
    state,
    grant: () => { state.value = 'granted' },
    deny: () => { state.value = 'denied' },
    reset: () => { state.value = null },
  }
}
