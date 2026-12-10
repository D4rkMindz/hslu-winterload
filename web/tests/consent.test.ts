import { ref } from 'vue'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useConsent } from '~/composables/useConsent'

beforeEach(() => {
  vi.stubGlobal('useCookie', (_n: string, o: { default?: () => unknown }) => ref(o.default?.() ?? null))
})

describe('useConsent', () => {
  it('cycles null, granted, denied, null', () => {
    const c = useConsent()
    expect(c.state.value).toBeNull()
    c.grant()
    expect(c.state.value).toBe('granted')
    c.deny()
    expect(c.state.value).toBe('denied')
    c.reset()
    expect(c.state.value).toBeNull()
  })
})
