export type SeriesRole = 'actual' | 'champion' | 'challenger' | 'baseline'

// Colour is never the only cue: each series has its own dash and marker.
export const palette: Record<SeriesRole, { cssVar: string, dash: 'solid' | 'dashed' | 'dotted', symbol: string }> = {
  actual: { cssVar: '--chart-actual', dash: 'solid', symbol: 'circle' },
  champion: { cssVar: '--chart-champion', dash: 'solid', symbol: 'diamond' },
  challenger: { cssVar: '--chart-challenger', dash: 'dashed', symbol: 'triangle' },
  baseline: { cssVar: '--chart-baseline', dash: 'dotted', symbol: 'rect' },
}

export const extraColors = ['--chart-error', '--chart-5', '--chart-6']

/** Resolved colour (client only; falls back to the light value during SSR). */
export function seriesColor(role: SeriesRole | string): string {
  const fallback: Record<string, string> = { actual: '#1f2937', champion: '#0072b2', challenger: '#b87400', baseline: '#007a59' }
  const cssVar = palette[role as SeriesRole]?.cssVar ?? role
  if (import.meta.server || typeof document === 'undefined') return fallback[role] ?? '#0072b2'
  return getComputedStyle(document.documentElement).getPropertyValue(cssVar).trim() || fallback[role] || '#0072b2'
}
