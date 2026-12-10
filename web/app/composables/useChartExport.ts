type Row = Record<string, unknown>

function cell(v: unknown): string {
  const s = v == null ? '' : String(v)
  return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s
}

/** RFC 4180: comma separated, CRLF, quotes doubled. */
export function toCsv(rows: Row[], columns: string[]): string {
  return [columns.map(cell).join(','), ...rows.map(r => columns.map(c => cell(r[c])).join(','))].join('\r\n')
}

export function downloadCsv(filename: string, rows: Row[], columns?: string[]): void {
  const cols = columns ?? Object.keys(rows[0] ?? {})
  const blob = new Blob(['﻿', toCsv(rows, cols)], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

export function useChartExport() {
  return { toCsv, downloadCsv }
}
