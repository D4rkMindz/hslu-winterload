import type { RouteLocationRaw } from 'vue-router'

export interface ScenarioQuery { temp?: number, cloud?: number, rad?: number, holiday?: string }

// Defaults mirror useForecast; default values are omitted from the URL like useQueryState does.
const DEFAULTS: Required<ScenarioQuery> = { temp: 0, cloud: 100, rad: 100, holiday: 'stored' }

export function forecastLink(day: string, scenario: ScenarioQuery = {}): RouteLocationRaw {
  const query: Record<string, string> = { day }
  for (const k of Object.keys(DEFAULTS) as (keyof ScenarioQuery)[]) {
    const v = scenario[k]
    if (v !== undefined && v !== DEFAULTS[k]) query[k] = String(v)
  }
  return { path: '/forecast', query }
}

export function overviewLink(start: string, end: string, models?: string[]): RouteLocationRaw {
  const query: Record<string, string> = { start, end }
  if (models?.length) query.models = models.join(',')
  return { path: '/overview', query }
}

export function modelLink(): RouteLocationRaw {
  return { path: '/model' }
}

export function runsLink(start: string, end: string): RouteLocationRaw {
  return { path: '/runs', query: { start, end } }
}
