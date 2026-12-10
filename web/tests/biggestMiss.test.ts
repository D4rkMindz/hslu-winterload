import { describe, expect, it } from 'vitest'
import { biggestMiss } from '../app/components/overview/biggestMiss'

describe('biggestMiss', () => {
  it('picks the Zurich day with the highest MAPE and skips hours missing a side', () => {
    const r = biggestMiss([
      { time: '2026-01-01T10:00:00Z', actual: 100, champion: 110 },
      { time: '2026-01-02T10:00:00Z', actual: 100, champion: 150 },
      { time: '2026-01-02T11:00:00Z', actual: null, champion: 900 },
      { time: '2026-01-03T10:00:00Z', actual: 100, champion: null },
    ])
    expect(r?.day).toBe('2026-01-02')
    expect(r?.mape).toBeCloseTo(0.5)
  })
  it('uses the Zurich day, and returns null without data', () => {
    expect(biggestMiss([{ time: '2026-01-01T23:30:00Z', actual: 10, champion: 11 }])?.day).toBe('2026-01-02')
    expect(biggestMiss([])).toBeNull()
  })
})
