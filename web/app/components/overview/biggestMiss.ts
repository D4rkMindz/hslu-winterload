import dayjs from 'dayjs'
import '~/utils/format' // registers the dayjs utc/timezone plugins

/** Zurich day with the highest champion MAPE, over hours where actual and champion both exist (actual > 0). */
export function biggestMiss(points: { time: string, actual: number | null, champion: number | null }[]): { day: string, mape: number } | null {
  const days = new Map<string, { sum: number, n: number }>()
  for (const p of points) {
    if (p.actual == null || p.champion == null || p.actual === 0) continue
    const day = dayjs(p.time).tz('Europe/Zurich').format('YYYY-MM-DD')
    const d = days.get(day) ?? { sum: 0, n: 0 }
    d.sum += Math.abs(p.champion - p.actual) / Math.abs(p.actual)
    d.n++
    days.set(day, d)
  }
  let best: { day: string, mape: number } | null = null
  for (const [day, { sum, n }] of days) if (!best || sum / n > best.mape) best = { day, mape: sum / n }
  return best
}
