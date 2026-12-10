import { describe, expect, it } from 'vitest'
import { formatMw, formatPercent, formatZurichTime } from '~/utils/format'

describe('formatZurichTime', () => {
  it('handles the 2026-10-25 DST change (CEST then CET)', () => {
    expect(formatZurichTime('2026-10-25T00:30:00Z')).toBe('2026-10-25 02:30') // +02:00
    expect(formatZurichTime('2026-10-25T01:30:00Z')).toBe('2026-10-25 02:30') // +01:00, repeated hour
    expect(formatZurichTime('2026-10-25T02:30:00Z')).toBe('2026-10-25 03:30')
  })
  it('uses the German pattern for de', () => {
    expect(formatZurichTime('2026-12-10T07:00:00Z', 'de')).toBe('10.12.2026 08:00')
  })
  it('null gives a dash', () => {
    expect(formatZurichTime(null)).toBe('—')
  })
})

describe('formatPercent / formatMw', () => {
  it('formats fractions', () => {
    expect(formatPercent(0.0615)).toBe('6.2 %')
    expect(formatPercent(0.5, 'en', 0)).toBe('50 %')
  })
  it('null gives a dash', () => {
    expect(formatPercent(null)).toBe('—')
    expect(formatMw(null)).toBe('—')
  })
  it('formats MW', () => {
    expect(formatMw(6500.4)).toBe('6,500 MW')
  })
})
