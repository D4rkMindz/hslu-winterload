import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

function keys(o: unknown, prefix = ''): string[] {
  if (o === null || typeof o !== 'object') return [prefix]
  return Object.entries(o).flatMap(([k, v]) => keys(v, prefix ? `${prefix}.${k}` : k))
}
const load = (l: string, f: string) => JSON.parse(readFileSync(new URL(`../i18n/locales/${l}/${f}.json`, import.meta.url), 'utf8'))

describe.each(['pages', 'story', 'common'])('%s.json', (f) => {
  it('en and de have identical key sets', () => {
    expect(keys(load('de', f)).sort()).toEqual(keys(load('en', f)).sort())
  })
})
