import { describe, expect, it } from 'vitest'
import { toCsv } from '~/composables/useChartExport'

describe('toCsv', () => {
  it('keeps header order and CRLF', () => {
    expect(toCsv([{ a: 1, b: 2 }], ['b', 'a'])).toBe('b,a\r\n2,1')
  })
  it('quotes commas, quotes and newlines', () => {
    expect(toCsv([{ a: 'x,y', b: 'say "hi"', c: 'l1\nl2' }], ['a', 'b', 'c']))
      .toBe('a,b,c\r\n"x,y","say ""hi""","l1\nl2"')
  })
  it('renders null as empty and empty rows as header only', () => {
    expect(toCsv([{ a: null }], ['a'])).toBe('a\r\n')
    expect(toCsv([], ['a', 'b'])).toBe('a,b')
  })
})
