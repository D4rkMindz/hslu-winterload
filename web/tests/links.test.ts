import { describe, expect, it } from 'vitest'
import { forecastLink, modelLink, overviewLink, runsLink } from '../app/utils/links'

describe('links', () => {
  it('forecastLink omits default scenario values', () => {
    expect(forecastLink('2026-01-05')).toEqual({ path: '/forecast', query: { day: '2026-01-05' } })
    expect(forecastLink('2026-01-05', { temp: -8, cloud: 100, holiday: 'full' }).query)
      .toEqual({ day: '2026-01-05', temp: '-8', holiday: 'full' })
  })
  it('overviewLink joins models', () => {
    expect(overviewLink('a', 'b', ['x', 'y'])).toEqual({ path: '/overview', query: { start: 'a', end: 'b', models: 'x,y' } })
    expect(overviewLink('a', 'b')).toEqual({ path: '/overview', query: { start: 'a', end: 'b' } })
  })
  it('model and runs', () => {
    expect(modelLink()).toEqual({ path: '/model' })
    expect(runsLink('a', 'b')).toEqual({ path: '/runs', query: { start: 'a', end: 'b' } })
  })
})
