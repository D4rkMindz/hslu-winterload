import { afterEach, describe, expect, it, vi } from 'vitest'
import { computed, ref } from 'vue'
import { DEFAULT_SCENARIO, scenarioDelta, useBaseForecast, useForecast } from '../app/composables/useForecast'

const h = (time: string, champion: number | null, skipped = false) => ({ time, skipped, champion })

describe('scenarioDelta', () => {
  it('computes peak, energy and peak hour, ignoring skipped and null hours', () => {
    const base = { hours: [h('t1', 10), h('t2', 12), h('t3', 11), h('t4', null)] }
    const sc = { hours: [h('t1', 11), h('t2', 15), h('t3', 99, true), h('t4', 5)] }
    expect(scenarioDelta(base, sc)).toEqual({ peakMw: 3, energyMwh: 4, peakTime: 't2' })
  })
  it('returns null without data', () => {
    expect(scenarioDelta(null, { hours: [] })).toBeNull()
    expect(scenarioDelta({ hours: [h('a', 1)] }, { hours: [h('b', 1)] })).toBeNull()
  })
})

describe('useBaseForecast', () => {
  afterEach(() => vi.unstubAllGlobals())
  it('never shares its key with a scenario forecast, not even the unchanged one', () => {
    vi.stubGlobal('ref', ref)
    vi.stubGlobal('computed', computed)
    vi.stubGlobal('useFetch', (_url: string, options: { key: { value: string }, query: { value: object } }) => options)
    const day = ref('2026-12-29')
    const base = useBaseForecast(day) as unknown as { key: { value: string }, query: { value: object } }
    const plain = useForecast(day, ref(DEFAULT_SCENARIO)) as unknown as typeof base
    expect(base.query.value).toEqual(plain.query.value)
    expect(base.key.value).not.toBe(plain.key.value)
  })
})

describe('useForecast', () => {
  afterEach(() => vi.unstubAllGlobals())
  it('lets components that show the same forecast wait for one request', () => {
    vi.stubGlobal('ref', ref)
    vi.stubGlobal('computed', computed)
    vi.stubGlobal('useFetch', (_url: string, options: object) => options)
    expect(useForecast(ref('2026-12-29'), ref(DEFAULT_SCENARIO))).toMatchObject({ dedupe: 'defer' })
  })
})
