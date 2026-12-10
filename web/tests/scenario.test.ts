import { describe, expect, it } from 'vitest'
import { clampScenario } from '~/composables/useForecast'
import { forecastDayError } from '~/composables/useDateRange'

const base = { temp: 0, cloud: 100, rad: 100, holiday: 'stored' }

describe('clampScenario', () => {
  it('rounds temp to 0.5 steps and clamps to -10..10', () => {
    expect(clampScenario({ ...base, temp: 0.3 }).temp).toBe(0.5)
    expect(clampScenario({ ...base, temp: 0.2 }).temp).toBe(0)
    expect(clampScenario({ ...base, temp: -10.4 }).temp).toBe(-10)
    expect(clampScenario({ ...base, temp: 12 }).temp).toBe(10)
    expect(clampScenario({ ...base, temp: -11 }).temp).toBe(-10)
  })
  it('clamps cloud to 0..200 in whole steps', () => {
    expect(clampScenario({ ...base, cloud: -5 }).cloud).toBe(0)
    expect(clampScenario({ ...base, cloud: 250 }).cloud).toBe(200)
    expect(clampScenario({ ...base, cloud: 99.6 }).cloud).toBe(100)
  })
  it('clamps radiation to 0..200', () => {
    expect(clampScenario({ ...base, rad: 201 }).rad).toBe(200)
  })
  it('keeps known holidays and resets unknown ones to stored', () => {
    expect(clampScenario({ ...base, holiday: 'none' }).holiday).toBe('none')
    expect(clampScenario({ ...base, holiday: 'full' }).holiday).toBe('full')
    expect(clampScenario({ ...base, holiday: 'x' }).holiday).toBe('stored')
  })
})

describe('forecastDayError', () => {
  const today = '2026-12-09'
  it('rejects days before the first forecast day', () => {
    expect(forecastDayError('2026-09-23', today)).toBe('pages.forecast.dayError')
  })
  it('accepts the first forecast day and tomorrow', () => {
    expect(forecastDayError('2026-09-24', today)).toBeNull()
    expect(forecastDayError('2026-12-10', today)).toBeNull()
  })
  it('rejects days after tomorrow', () => {
    expect(forecastDayError('2026-12-11', today)).toBe('pages.forecast.dayError')
  })
  it('rejects impossible or malformed dates', () => {
    expect(forecastDayError('2026-13-01', today)).toBe('pages.forecast.dayError')
    expect(forecastDayError('abc', today)).toBe('pages.forecast.dayError')
  })
})
