// Mirrors the FastAPI contract (docs/plans/ui.md section 2). Times: ISO 8601 with offset; dates: YYYY-MM-DD; load in MW; MAPE as fraction.
export type Role = 'champion' | 'challenger' | 'baseline'
export type TrainingEndSource = 'tag' | 'created_at'

export interface SeriesPoint { time: string, actual: number | null, champion: number | null, challenger: number | null, baseline: number | null }
export interface OverviewSeries {
  start: string
  end: string
  models: { role: Role, model_id: string | null }[]
  points: SeriesPoint[]
}

export interface LastRun {
  id: string
  started_at: string
  completed_at: string
  target_day: string
  run_type: 'scheduled' | 'manual'
  rows_written: number
  skipped_hours: string[]
}
export interface OverviewKpis {
  window: { start: string, end: string }
  mape_7d: { champion: number | null, challenger: number | null, baseline: number | null, hours: number }
  freshness: { newest_load_hour: string | null, champion_model_id: string | null, last_run: LastRun | null }
}

export interface WeatherPoint { time: string, temperature_2m: number | null, cloud_cover: number | null, shortwave_radiation: number | null }
export interface OverviewWeather { day: string, points: WeatherPoint[] }

export interface HeatmapCell { weekday: number, hour: number, mape: number | null, n: number }
export interface OverviewHeatmap { role: Role, cells: HeatmapCell[] }

export type Holiday = 'stored' | 'none' | 'full'
export interface ForecastInputs {
  temperature_2m: number | null
  cloud_cover: number | null
  shortwave_radiation: number | null
  holiday_share_ch: number | null
  hour: number
  day_of_week: number
  month: number
  is_weekend: number
  load_lag_48h: number | null
  load_lag_72h: number | null
  load_lag_168h: number | null
}
export interface ForecastHour {
  time: string
  skipped: boolean
  missing: string[]
  actual: number | null
  champion: number | null
  baseline: number | null
  inputs: ForecastInputs
  contributions: Record<string, number> | null
}
export interface Forecast {
  day: string
  model_id: string
  in_sample: boolean
  training_end: string | null
  training_end_source: TrainingEndSource | null
  what_if: { temp_offset: number, cloud_scale: number, radiation_scale: number, holiday: string }
  expected_value: number | null
  hours: ForecastHour[]
}

export interface ModelInfo {
  registered_model: string
  alias: string
  version: string
  created_at: string
  model_id: string
  tags: { holdout_mape: number | null, promoted_at: string | null, training_end: string | null, training_end_source: TrainingEndSource | null }
  links: { model: string, mlflow: string }
}

export interface DriftColumn { name: string, score: number, drifted: boolean, method: string | null }
export interface DriftLatest {
  run_id: string
  started_at: string
  drift_share: number
  threshold_share: number
  drifted_columns: number
  retrain: boolean
  /** The champion/challenger run of the drift run's day; null if retraining did not run. */
  retrain_run: { run_url: string, promoted: boolean } | null
  reference_kind: string
  columns: DriftColumn[]
  run_url: string
  report_url: string | null
}
export interface DriftHistoryItem {
  run_id: string
  started_at: string
  drift_share: number | null
  threshold_share: number | null
  model_mape_7d: number | null
  baseline_mape_7d: number | null
  run_url: string
}
export interface Drift { latest: DriftLatest | null, history: DriftHistoryItem[] }

export interface RunItem {
  id: string
  started_at: string
  completed_at: string
  target_day: string
  run_type: string
  kestra_execution_id: string | null
  rows_written: Record<Role, number>
  skipped_hours: number
}
export interface Runs { runs: RunItem[] }

export interface Story {
  load: { newest_hour: string, newest_mw: number } | null
  model: { model_id: string, holdout_mape: number | null, promoted_at: string | null } | null
  mape_7d: { champion: number | null, baseline: number | null } | null
  drift: { drift_share: number, threshold_share: number, started_at: string } | null
  forecast_runs_30d: number | null
  unavailable: ('bigquery' | 'mlflow')[]
}
