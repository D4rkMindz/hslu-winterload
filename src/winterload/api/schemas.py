"""Response models of docs/plans/ui.md section 2; field names are the contract with the Nuxt BFF."""

from typing import Literal

from pydantic import BaseModel

Source = Literal["bigquery", "mlflow"]


class ErrorBody(BaseModel):
    error: str
    source: Source


class ModelRef(BaseModel):
    role: Literal["champion", "challenger", "baseline"]
    model_id: str | None


class SeriesPoint(BaseModel):
    time: str
    actual: float | None
    champion: float | None
    challenger: float | None
    baseline: float | None


class Series(BaseModel):
    start: str
    end: str
    models: list[ModelRef]
    points: list[SeriesPoint]


class Window(BaseModel):
    start: str
    end: str


class Mape7d(BaseModel):
    champion: float | None
    challenger: float | None
    baseline: float | None
    hours: int


class LastRun(BaseModel):
    id: str
    started_at: str
    completed_at: str
    target_day: str
    run_type: str
    rows_written: int
    skipped_hours: list[str]


class Freshness(BaseModel):
    newest_load_hour: str | None
    champion_model_id: str | None
    last_run: LastRun | None


class Kpis(BaseModel):
    window: Window
    mape_7d: Mape7d
    freshness: Freshness


class WeatherPoint(BaseModel):
    time: str
    temperature_2m: float | None
    cloud_cover: float | None
    shortwave_radiation: float | None


class Weather(BaseModel):
    day: str
    points: list[WeatherPoint]


class HeatCell(BaseModel):
    weekday: int
    hour: int
    mape: float | None
    n: int


class Heatmap(BaseModel):
    role: str
    cells: list[HeatCell]


class WhatIfEcho(BaseModel):
    temp_offset: float
    cloud_scale: float
    radiation_scale: float
    holiday: str


class ForecastHour(BaseModel):
    time: str
    skipped: bool
    missing: list[str]
    actual: float | None
    champion: float | None
    baseline: float | None
    inputs: dict[str, float | int | None]
    contributions: dict[str, float] | None


class Forecast(BaseModel):
    day: str
    model_id: str
    in_sample: bool
    training_end: str | None
    training_end_source: Literal["tag", "created_at"] | None
    what_if: WhatIfEcho
    expected_value: float | None
    hours: list[ForecastHour]


class ModelTags(BaseModel):
    holdout_mape: float | None
    promoted_at: str | None
    training_end: str | None
    training_end_source: Literal["tag", "created_at"] | None


class ModelLinks(BaseModel):
    model: str
    mlflow: str


class ModelInfo(BaseModel):
    registered_model: str
    alias: str
    version: str
    created_at: str
    model_id: str
    tags: ModelTags
    links: ModelLinks


class DriftColumn(BaseModel):
    name: str
    score: float | None
    drifted: bool
    method: str | None


class RetrainRun(BaseModel):
    run_url: str
    promoted: bool


class DriftLatest(BaseModel):
    run_id: str
    started_at: str
    drift_share: float
    threshold_share: float | None
    drifted_columns: int
    retrain: bool
    retrain_run: RetrainRun | None
    reference_kind: str | None
    columns: list[DriftColumn]
    run_url: str
    report_url: str | None


class DriftPoint(BaseModel):
    run_id: str
    started_at: str
    drift_share: float | None
    threshold_share: float | None
    model_mape_7d: float | None
    baseline_mape_7d: float | None
    run_url: str


class Drift(BaseModel):
    latest: DriftLatest | None
    history: list[DriftPoint]


class RowsWritten(BaseModel):
    champion: int
    challenger: int
    baseline: int


class RunItem(BaseModel):
    id: str
    started_at: str
    completed_at: str
    target_day: str
    run_type: str
    kestra_execution_id: str | None
    rows_written: RowsWritten
    skipped_hours: int


class Runs(BaseModel):
    runs: list[RunItem]


class StoryLoad(BaseModel):
    newest_hour: str
    newest_mw: float


class StoryModel(BaseModel):
    model_id: str
    holdout_mape: float | None
    promoted_at: str | None


class StoryMape(BaseModel):
    champion: float | None
    baseline: float | None


class StoryDrift(BaseModel):
    drift_share: float
    threshold_share: float | None
    started_at: str


class Story(BaseModel):
    load: StoryLoad | None
    model: StoryModel | None
    mape_7d: StoryMape | None
    drift: StoryDrift | None
    forecast_runs_30d: int | None
    unavailable: list[Source]
