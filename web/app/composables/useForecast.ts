export interface Scenario { temp: number, cloud: number, rad: number, holiday: string }

/** One shared request per (day, scenario): components using the same key share it. Nuxt's default ('cancel') would start
 * one request per component and abort the others, but the server's rate limit counts aborted ones too. */
export function useForecast(day: Ref<string>, scenario: Ref<Scenario>, name = 'forecast') {
  const query = computed(() => ({
    day: day.value,
    temp_offset: scenario.value.temp,
    cloud_scale: scenario.value.cloud,
    radiation_scale: scenario.value.rad,
    holiday: scenario.value.holiday,
  }))
  return useFetch<Forecast>('/api/forecast', { query, server: false, lazy: true, dedupe: 'defer', key: computed(() => `${name}:${JSON.stringify(query.value)}`) })
}

/** The forecast without changes, the reference for every scenario. It needs its own key: Nuxt runs the first caller's fetch
 * for all callers of a key, so under the plain key a changed scenario would overwrite this reference. */
export function useBaseForecast(day: Ref<string>) {
  return useForecast(day, ref(DEFAULT_SCENARIO), 'forecast-base')
}

export function useScenario() {
  const temp = useQueryState('temp', 0)
  const cloud = useQueryState('cloud', 100)
  const rad = useQueryState('rad', 100)
  const holiday = useQueryState('holiday', 'stored')
  const scenario = computed<Scenario>(() => ({ temp: temp.value, cloud: cloud.value, rad: rad.value, holiday: holiday.value }))
  return { temp, cloud, rad, holiday, scenario }
}

const HOLIDAYS = ['stored', 'none', 'full']
const clamp = (n: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, n))

/** Pure scenario rules: round to the slider step, clamp to the range, unknown holiday -> 'stored'. */
export function clampScenario(s: Scenario): Scenario {
  const num = (v: number, step: number, lo: number, hi: number) => clamp(Math.round(v / step) * step, lo, hi)
  return {
    temp: num(s.temp, 0.5, -10, 10),
    cloud: num(s.cloud, 1, 0, 200),
    rad: num(s.rad, 1, 0, 200),
    holiday: HOLIDAYS.includes(s.holiday) ? s.holiday : 'stored',
  }
}

export const DEFAULT_SCENARIO: Scenario = { temp: 0, cloud: 100, rad: 100, holiday: 'stored' }
export const isDefaultScenario = (s: Scenario) => (Object.keys(DEFAULT_SCENARIO) as (keyof Scenario)[]).every(k => s[k] === DEFAULT_SCENARIO[k])

export interface ScenarioDelta { peakMw: number, energyMwh: number, peakTime: string }

type HourLike = { time: string, skipped: boolean, champion: number | null }

/** Scenario vs "no change": peak MW delta, daily MWh delta (hourly MW sums) and the scenario's peak hour.
 * Only hours present, not skipped and with a champion value in both forecasts count. Null when none do. */
export function scenarioDelta(base: { hours: HourLike[] } | null | undefined, scenario: { hours: HourLike[] } | null | undefined): ScenarioDelta | null {
  if (!base || !scenario) return null
  const b = new Map(base.hours.filter(h => !h.skipped && h.champion != null).map(h => [h.time, h.champion as number]))
  const pairs = scenario.hours.filter(h => !h.skipped && h.champion != null && b.has(h.time)).map(h => ({ time: h.time, s: h.champion as number, b: b.get(h.time) as number }))
  if (!pairs.length) return null
  const peak = pairs.reduce((m, p) => (p.s > m.s ? p : m))
  return {
    peakMw: peak.s - Math.max(...pairs.map(p => p.b)),
    energyMwh: pairs.reduce((a, p) => a + p.s - p.b, 0),
    peakTime: peak.time,
  }
}
