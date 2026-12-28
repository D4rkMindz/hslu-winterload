"""Scores a weather forecast against a reference, reviewer point A1."""

from dataclasses import dataclass

import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_absolute_percentage_error

from winterload.forecast.features.dataset import WEATHER_COLUMNS

KELVIN_OFFSET = 273.15


@dataclass(frozen=True)
class WeatherScore:
    hours: int
    temperature_2m_mae: float
    cloud_cover_mae: float
    shortwave_radiation_mae: float
    temperature_2m_mape_kelvin: float


def score_forecast(forecast: pd.DataFrame, truth: pd.DataFrame) -> WeatherScore:
    """Both frames hold one row per hour and city, and rows without a value on either side drop out.

    MAPE divides by the truth. Celsius crosses zero in winter, so temperature MAPE uses Kelvin. Cloud
    cover and radiation sit at zero too often for a MAPE, so they only get a MAE.
    """
    joined = forecast.merge(truth, on=["event_timestamp", "location_id"], suffixes=("", "_truth"))
    joined = joined.dropna(subset=[*WEATHER_COLUMNS, *[f"{column}_truth" for column in WEATHER_COLUMNS]])

    def column_mae(column: str) -> float:
        return mean_absolute_error(joined[f"{column}_truth"], joined[column])

    return WeatherScore(
        hours=len(joined),
        temperature_2m_mae=column_mae("temperature_2m"),
        cloud_cover_mae=column_mae("cloud_cover"),
        shortwave_radiation_mae=column_mae("shortwave_radiation"),
        temperature_2m_mape_kelvin=mean_absolute_percentage_error(joined["temperature_2m_truth"] + KELVIN_OFFSET,
                                                                  joined["temperature_2m"] + KELVIN_OFFSET),
    )
