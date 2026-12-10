import type { H3Event } from 'h3'

type Query = Record<string, string | number | boolean | undefined>

/** GET the FastAPI app. 422 stays 422 (validation detail only), everything else becomes 503 `{error, source}`. */
export async function apiGet<T>(_event: H3Event, path: string, query?: Query): Promise<T> {
  try {
    return await $fetch<T>(`${useRuntimeConfig().apiBase}${path}`, { query })
  }
  catch (e) {
    const err = e as { statusCode?: number, data?: { detail?: unknown, source?: string } }
    if (err.statusCode === 422) {
      throw createError({ statusCode: 422, data: { detail: err.data?.detail ?? [] } })
    }
    const source = err.data?.source === 'mlflow' || err.data?.source === 'bigquery' ? err.data.source : 'api'
    throw createError({ statusCode: 503, data: { error: 'temporarily unavailable', source } })
  }
}
