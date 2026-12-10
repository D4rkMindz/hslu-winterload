import type { H3Event } from 'h3'
import type { Story } from '#shared/types/api'

const keys: string[] = []
const pick = (event: H3Event) => {
  const q = getQuery(event)
  return Object.fromEntries(keys.filter(k => q[k] != null && q[k] !== '').map(k => [k, String(q[k])]))
}

export default defineEventHandler(
  event => apiGet<Story>(event, '/api/story', pick(event)),
)
