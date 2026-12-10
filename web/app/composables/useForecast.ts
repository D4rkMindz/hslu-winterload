export interface Scenario { temp: number, cloud: number, rad: number, holiday: string }

/** One shared fetch per (day, scenario): components using the same key share the payload. */
export function useForecast(day: Ref<string>, scenario: Ref<Scenario>) {
  const query = computed(() => ({
    day: day.value,
    temp_offset: scenario.value.temp,
    cloud_scale: scenario.value.cloud,
    radiation_scale: scenario.value.rad,
    holiday: scenario.value.holiday,
  }))
  return useFetch<Forecast>('/api/forecast', { query, key: computed(() => `forecast:${JSON.stringify(query.value)}`) })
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
