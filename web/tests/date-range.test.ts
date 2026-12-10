import { describe, expect, it } from 'vitest'
import { FIRST_FORECAST_DAY, FIRST_OVERVIEW_DAY, MAX_RANGE_DAYS, rangeError } from '~/composables/useDateRange'

const T = '2026-12-10' // tomorrow

describe('rangeError', () => {
  it('constants', () => {
    expect(FIRST_OVERVIEW_DAY).toBe('2026-09-23')
    expect(FIRST_FORECAST_DAY).toBe('2026-09-24')
    expect(MAX_RANGE_DAYS).toBe(92)
  })
  it('accepts valid ranges, including the first day and tomorrow', () => {
    expect(rangeError('2026-09-23', '2026-09-23', T)).toBeNull()
    expect(rangeError('2026-12-01', T, T)).toBeNull()
  })
  it('rejects bad format, order, min, max', () => {
    expect(rangeError('2026-9-23', '2026-10-01', T)).toBe('invalid')
    expect(rangeError('2026-10-02', '2026-10-01', T)).toBe('order')
    expect(rangeError('2026-09-22', '2026-10-01', T)).toBe('min')
    expect(rangeError('2026-12-01', '2026-12-11', T)).toBe('max')
  })
  it('limits the span to 92 days inclusive', () => {
    expect(rangeError('2026-09-23', '2026-12-23', '2027-01-01')).toBeNull() // 92 days
    expect(rangeError('2026-09-23', '2026-12-24', '2027-01-01')).toBe('span') // 93 days
  })
})
