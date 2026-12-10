import type { H3Event } from 'h3'
import type { Drift } from '#shared/types/api'

const keys = ['days']
const pick = (event: H3Event) => {
  const q = getQuery(event)
  return Object.fromEntries(keys.filter(k => q[k] != null && q[k] !== '').map(k => [k, String(q[k])]))
}

export default defineEventHandler(
  event => apiGet<Drift>(event, '/api/drift', pick(event)),
)
