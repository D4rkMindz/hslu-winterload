import { describe, expect, it } from 'vitest'
import { scenarioDelta } from '../app/composables/useForecast'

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
