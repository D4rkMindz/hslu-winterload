import type { H3Event } from 'h3'
import type { Forecast } from '#shared/types/api'

const keys = ['day', 'temp_offset', 'cloud_scale', 'radiation_scale', 'holiday', 'contributions']
const pick = (event: H3Event) => {
  const q = getQuery(event)
  return Object.fromEntries(keys.filter(k => q[k] != null && q[k] !== '').map(k => [k, String(q[k])]))
}

export default defineEventHandler(
  event => apiGet<Forecast>(event, '/api/forecast', pick(event)),
)
