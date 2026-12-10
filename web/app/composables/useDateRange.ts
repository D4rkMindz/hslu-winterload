import dayjs from 'dayjs'
import '~/utils/format' // registers the dayjs utc/timezone plugins

export const FIRST_OVERVIEW_DAY = '2026-09-23'
export const FIRST_FORECAST_DAY = '2026-09-24'
export const MAX_RANGE_DAYS = 92

export function zurichDay(offset = 0): string {
  return dayjs().tz('Europe/Zurich').add(offset, 'day').format('YYYY-MM-DD')
}

export type DateRangeError = 'invalid' | 'order' | 'min' | 'max' | 'span'

/** Pure validation of an overview-style range (inclusive days); null = valid. */
export function rangeError(start: string, end: string, tomorrow = zurichDay(1)): DateRangeError | null {
  const re = /^\d{4}-\d{2}-\d{2}$/
  if (!re.test(start) || !re.test(end)) return 'invalid'
  if (start > end) return 'order'
  if (start < FIRST_OVERVIEW_DAY) return 'min'
  if (end > tomorrow) return 'max'
  if (dayjs(end).diff(dayjs(start), 'day') + 1 > MAX_RANGE_DAYS) return 'span'
  return null
}

/** `start`/`end` in the query string (defaults: offsets from today, clamped to the first allowed day). */
export function useDateRange(startOffset: number, endOffset: number) {
  const route = useRoute()
  const router = useRouter()
  const dStart = zurichDay(startOffset) < FIRST_OVERVIEW_DAY ? FIRST_OVERVIEW_DAY : zurichDay(startOffset)
  const dEnd = zurichDay(endOffset)
  const start = useQueryState('start', dStart)
  const end = useQueryState('end', dEnd)
  const error = computed(() => rangeError(start.value, end.value))
  /** Both keys in one navigation (two setters in a row would overwrite each other). */
  function setRange(s: string, e: string) {
    const query: Record<string, unknown> = Object.fromEntries(Object.entries(route.query).filter(([k]) => k !== 'start' && k !== 'end'))
    if (s !== dStart) query.start = s
    if (e !== dEnd) query.end = e
    router.replace({ query })
  }
  /** Last `n` days ending at `endOffset` from today. */
  function preset(n: number) {
    const e = zurichDay(endOffset)
    const s = dayjs(e).subtract(n - 1, 'day').format('YYYY-MM-DD')
    setRange(s < FIRST_OVERVIEW_DAY ? FIRST_OVERVIEW_DAY : s, e)
  }
  return { start, end, error, setRange, preset }
}

/** Forecast day must be YYYY-MM-DD within FIRST_FORECAST_DAY..today+1; returns an i18n key or null. */
export function forecastDayError(day: string, today: string): string | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day) || !dayjs(day).isValid()) return 'pages.forecast.dayError'
  const max = dayjs(today).add(1, 'day').format('YYYY-MM-DD')
  return day >= FIRST_FORECAST_DAY && day <= max ? null : 'pages.forecast.dayError'
}
