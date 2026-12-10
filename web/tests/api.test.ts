import { beforeEach, describe, expect, it, vi } from 'vitest'
import { apiGet } from '../server/utils/api'

const $fetch = vi.fn()
beforeEach(() => {
  $fetch.mockReset()
  vi.stubGlobal('$fetch', $fetch)
  vi.stubGlobal('useRuntimeConfig', () => ({ apiBase: 'http://api:8000' }))
  vi.stubGlobal('createError', (o: object) => Object.assign(new Error('h3'), o))
})
const ev = {} as never

describe('apiGet', () => {
  it('returns data and calls the base URL', async () => {
    $fetch.mockResolvedValue({ ok: 1 })
    expect(await apiGet(ev, '/api/x', { a: 1 })).toEqual({ ok: 1 })
    expect($fetch).toHaveBeenCalledWith('http://api:8000/api/x', { query: { a: 1 } })
  })
  it('keeps 422 with detail', async () => {
    $fetch.mockRejectedValue({ statusCode: 422, data: { detail: [{ msg: 'bad' }] } })
    await expect(apiGet(ev, '/p')).rejects.toMatchObject({ statusCode: 422, data: { detail: [{ msg: 'bad' }] } })
  })
  it('maps 503 with source', async () => {
    $fetch.mockRejectedValue({ statusCode: 503, data: { error: 'x', source: 'mlflow' } })
    await expect(apiGet(ev, '/p')).rejects.toMatchObject({ statusCode: 503, data: { error: 'temporarily unavailable', source: 'mlflow' } })
  })
  it('maps network errors to 503', async () => {
    $fetch.mockRejectedValue(new TypeError('fetch failed'))
    await expect(apiGet(ev, '/p')).rejects.toMatchObject({ statusCode: 503, data: { source: 'api' } })
  })
})
