"""Backfills weather_measurements_stats with Open-Meteo's observed (short-lead) weather per city,
one Parquet file per day under weather_measurements/ -- same resumable layout as
weather_forecast_backfill.py, so a long backfill checkpoints as it goes and rerunning the same command
resumes by skipping any day that already has a file.
"""

import datetime as dt

import pandas as pd

from winterload import COORDINATES, Coordinate
from winterload.pipeline.features.openmeteo import DayResult, OpenMeteoBackfillPipeline
from winterload.source.openmeteo import HOURLY_VARIABLES, OpenMeteo, OpenMeteoModelResult


class WeatherMeasurementsBackfill(OpenMeteoBackfillPipeline):
    name = "weather_measurements_stats"
    table = "weather_measurements"

    def expected_rows(self, day: dt.date) -> int:
        # UTC day, ECMWF + ERA5 rows. ERA5 rows exist with NaN values while it lags, so only rows are counted.
        return len(COORDINATES) * 24 * 2

    def load_day(self, client: OpenMeteo, target_day: dt.date,
                 cities: list[Coordinate] = COORDINATES) -> DayResult:
        rows = {}

        # ERA5 lags by days. Newer days get empty ERA5 rows until a rerun with --force.
        for city in cities:
            rows[city["name"]] = (
                client.get_weather_historic(city["lat"], city["lon"], start_date=target_day, end_date=target_day)
                | client.get_weather_reanalysis(city["lat"], city["lon"], start_date=target_day, end_date=target_day)
            )

        return rows

    def transform_day(self, target_day: dt.date, openmeteo_result: OpenMeteoModelResult) -> pd.DataFrame:
        return pd.DataFrame(openmeteo_result["hourly"])

    def feature_columns(self) -> list[str]:
        return ["event_timestamp", "location_id", "model", *HOURLY_VARIABLES]
