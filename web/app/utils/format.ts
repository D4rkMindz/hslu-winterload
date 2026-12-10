import dayjs from 'dayjs'
import utc from 'dayjs/plugin/utc'
import timezone from 'dayjs/plugin/timezone'

dayjs.extend(utc)
dayjs.extend(timezone)

const ZONE = 'Europe/Zurich'

export function formatMw(value: number | null | undefined, locale = 'en'): string {
  if (value == null || Number.isNaN(value)) return '—'
  return `${new Intl.NumberFormat(locale, { maximumFractionDigits: 0 }).format(value)} MW`
}

/** `fraction` 0.0615 -> "6.2 %" */
export function formatPercent(fraction: number | null | undefined, locale = 'en', digits = 1): string {
  if (fraction == null || Number.isNaN(fraction)) return '—'
  return `${new Intl.NumberFormat(locale, { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(fraction * 100)} %`
}

export function formatZurichTime(iso: string | null | undefined, locale = 'en'): string {
  if (!iso) return '—'
  return dayjs(iso).tz(ZONE).format(locale.startsWith('de') ? 'DD.MM.YYYY HH:mm' : 'YYYY-MM-DD HH:mm')
}
