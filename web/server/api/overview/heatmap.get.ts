import type { H3Event } from 'h3'
import type { OverviewHeatmap } from '#shared/types/api'

const keys = ['start', 'end', 'role']
const pick = (event: H3Event) => {
  const q = getQuery(event)
  return Object.fromEntries(keys.filter(k => q[k] != null && q[k] !== '').map(k => [k, String(q[k])]))
}

export default defineEventHandler(
  event => apiGet<OverviewHeatmap>(event, '/api/overview/heatmap', pick(event)),
)
