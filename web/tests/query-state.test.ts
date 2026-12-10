import { computed, reactive } from 'vue'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { parseQueryValue, useQueryState } from '~/composables/useQueryState'
import { useScenario } from '~/composables/useForecast'

const route = reactive<{ query: Record<string, string> }>({ query: {} })
const router = { replace: vi.fn(({ query }: { query: Record<string, string> }) => { route.query = query }) }

beforeEach(() => {
  route.query = {}
  router.replace.mockClear()
  vi.stubGlobal('computed', computed)
  vi.stubGlobal('useRoute', () => route)
  vi.stubGlobal('useRouter', () => router)
  vi.stubGlobal('useQueryState', useQueryState)
})

describe('parseQueryValue', () => {
  it('parses by fallback type', () => {
    expect(parseQueryValue('2.5', 0)).toBe(2.5)
    expect(parseQueryValue('true', false)).toBe(true)
    expect(parseQueryValue('abc', 'x')).toBe('abc')
    expect(parseQueryValue(['3', '4'], 0)).toBe(3)
  })
  it('falls back on invalid input', () => {
    expect(parseQueryValue('abc', 5)).toBe(5)
    expect(parseQueryValue('', 5)).toBe(5)
    expect(parseQueryValue('Infinity', 5)).toBe(5)
    expect(parseQueryValue('yes', true)).toBe(true)
    expect(parseQueryValue(undefined, 'd')).toBe('d')
  })
})

describe('useQueryState', () => {
  it('reads typed value and omits defaults when writing', async () => {
    const s = useQueryState('temp', 0)
    expect(s.value).toBe(0)
    s.value = 2
    await Promise.resolve()
    expect(route.query).toEqual({ temp: '2' })
    expect(s.value).toBe(2)
    s.value = 0
    await Promise.resolve()
    expect(route.query).toEqual({})
  })
  it('keeps other keys and falls back on garbage', async () => {
    route.query = { other: 'x', temp: 'zzz' }
    const s = useQueryState('temp', 1)
    expect(s.value).toBe(1)
    s.value = 3
    await Promise.resolve()
    expect(route.query).toEqual({ other: 'x', temp: '3' })
  })
})

describe('useScenario defaults', () => {
  it('has neutral defaults', () => {
    expect(useScenario().scenario.value).toEqual({ temp: 0, cloud: 100, rad: 100, holiday: 'stored' })
  })
})
