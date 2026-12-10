import type { H3Event } from 'h3'
import type { OverviewWeather } from '#shared/types/api'

const keys = ['day']
const pick = (event: H3Event) => {
  const q = getQuery(event)
  return Object.fromEntries(keys.filter(k => q[k] != null && q[k] !== '').map(k => [k, String(q[k])]))
}

export default defineEventHandler(
  event => apiGet<OverviewWeather>(event, '/api/overview/weather', pick(event)),
)
