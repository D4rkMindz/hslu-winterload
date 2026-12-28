import datetime as dt

import numpy as np
import pandas as pd
import pytest

from winterload.forecast.dashboard import (
    FIRST_FORECAST_DAY,
    FIRST_OVERVIEW_DAY,
    InvalidRequest,
    apply_what_if,
    drift_history,
    drift_latest,
    error_heatmap,
    is_in_sample,
    mape_by_model,
    skipped_hours,
    validate_forecast_day,
    validate_overview_range,
)
from winterload.forecast.evaluation.splits import TEST_END

TODAY = dt.date(2026, 12, 9)


def hourly(start, end, value):
    index = pd.date_range(start, end, freq="h", tz="UTC", inclusive="left")
    return pd.Series(value, index=index, dtype="float64")


def test_guard_constants_derive_from_the_test_year():
    assert FIRST_OVERVIEW_DAY == TEST_END == dt.date(2026, 9, 23)
    assert FIRST_FORECAST_DAY == dt.date(2026, 9, 24)


def test_range_and_day_guards():
    validate_overview_range(dt.date(2026, 9, 23), TODAY, TODAY)
    for start, end in [(dt.date(2026, 9, 22), TODAY), (TODAY, dt.date(2026, 12, 11)), (TODAY, dt.date(2026, 12, 8))]:
        with pytest.raises(InvalidRequest):
            validate_overview_range(start, end, TODAY)
    validate_forecast_day(dt.date(2026, 9, 24), TODAY)
    for day in (dt.date(2026, 9, 23), dt.date(2026, 12, 11)):
        with pytest.raises(InvalidRequest):
            validate_forecast_day(day, TODAY)


def test_apply_what_if_copies_and_changes_only_the_weather():
    frame = pd.DataFrame({"temperature_2m": [1.0, np.nan], "cloud_cover": [70.0, 20.0],
                          "shortwave_radiation": [10.0, 20.0], "holiday_share_ch": [0.2, 0.2], "hour": [1, 2]})
    changed = apply_what_if(frame, 2.0, 200, 0, "full")
    assert changed["temperature_2m"].iloc[0] == 3.0 and np.isnan(changed["temperature_2m"].iloc[1])
    assert list(changed["cloud_cover"]) == [100.0, 40.0] and list(changed["shortwave_radiation"]) == [0.0, 0.0]
    assert list(changed["holiday_share_ch"]) == [1.0, 1.0] and list(changed["hour"]) == [1, 2]
    assert frame["temperature_2m"].iloc[0] == 1.0 and frame["holiday_share_ch"].iloc[0] == 0.2
    assert list(apply_what_if(frame, 0, 100, 100, "stored")["holiday_share_ch"]) == [0.2, 0.2]
    with pytest.raises(InvalidRequest):
        apply_what_if(frame, 0, 100, 100, "x")


def test_is_in_sample_end_is_exclusive():
    end = dt.date(2026, 11, 1)
    assert is_in_sample(dt.date(2026, 10, 31), end) and not is_in_sample(end, end)
    assert not is_in_sample(end, None)


def test_mape_by_model_uses_the_hours_both_exist():
    actual = hourly("2026-12-01", "2026-12-02", 100.0)
    forecasts = {"champion": actual * 1.1, "challenger": pd.Series(np.nan, index=actual.index),
                 "baseline": (actual * 0.9).iloc[:10]}
    actual.iloc[0] = np.nan
    result = mape_by_model(actual, forecasts)
    assert result["champion"][0] == pytest.approx(0.1) and result["champion"][1] == 23
    assert result["challenger"] == (None, 0)
    assert result["baseline"] == (pytest.approx(0.1), 9)


def test_error_heatmap_is_168_cells_in_zurich_time():
    # 2026-12-06 is a Sunday. 23:00 UTC on Saturday is 00:00 Sunday in Zurich.
    actual = hourly("2026-12-05 23:00", "2026-12-06 01:00", 100.0)
    cells = error_heatmap(actual, actual * 1.2)
    assert len(cells) == 168 and list(cells.columns) == ["weekday", "hour", "mape", "n"]
    filled = cells[cells["n"] > 0]
    assert [(w, h) for w, h in zip(filled["weekday"], filled["hour"])] == [(6, 0), (6, 1)]
    assert filled["mape"].tolist() == pytest.approx([0.2, 0.2])
    assert cells["mape"].isna().sum() == 166


def test_error_heatmap_on_a_dst_change_day():
    # 2026-10-25: clocks go back, the local day has 25 hours and 02:00 occurs twice (a Sunday).
    actual = hourly("2026-10-24 22:00", "2026-10-25 23:00", 100.0)
    cells = error_heatmap(actual, actual * 1.1)
    sunday = cells[cells["weekday"] == 6].set_index("hour")["n"]
    assert len(cells) == 168 and sunday.sum() == 25 and sunday[2] == 2
    assert cells["n"].sum() == 25
    # 2026-03-29: clocks go forward, 02:00 does not exist.
    spring = error_heatmap(hourly("2026-03-28 23:00", "2026-03-29 22:00", 100.0),
                           hourly("2026-03-28 23:00", "2026-03-29 22:00", 90.0))
    sunday = spring[spring["weekday"] == 6].set_index("hour")["n"]
    assert sunday.sum() == 23 and sunday[2] == 0


@pytest.mark.parametrize(("day", "count"), [(dt.date(2026, 12, 10), 24), (dt.date(2026, 3, 29), 23),
                                            (dt.date(2026, 10, 25), 25)])
def test_skipped_hours_by_day_length(day, count):
    start = pd.Timestamp(day, tz="Europe/Zurich").tz_convert("UTC")
    everything = pd.date_range(start, periods=count, freq="h")
    assert skipped_hours(day, everything) == []
    missing = skipped_hours(day, everything[2:-1])
    assert missing == [everything[0], everything[1], everything[-1]]
    assert len(skipped_hours(day, pd.DatetimeIndex([], tz="UTC"))) == count


COLUMNS = ["run_id", "experiment_id", "start_time", "metrics.drifted_columns", "metrics.drift_share",
           "metrics.threshold_share", "metrics.score.temperature_2m", "metrics.score.cloud_cover",
           "metrics.drifted.temperature_2m", "metrics.drifted.cloud_cover", "params.method.temperature_2m",
           "params.retrain", "params.reference_kind", "metrics.model_mape_7d", "metrics.baseline_mape_7d"]


def drift_table():
    nan = np.nan
    rows = [
        ["d1", "7", pd.Timestamp("2026-12-01 05:00", tz="UTC"), 0.0, 0.0, 0.5, 0.01, 0.02, 0.0, 0.0, "psi",
         "False", "training", nan, nan],
        ["d2", "7", pd.Timestamp("2026-12-08 05:00", tz="UTC"), 1.0, 0.5, 0.5, 0.3, nan, 1.0, nan, "wasserstein",
         "True", "training", nan, nan],
        ["m1", "7", pd.Timestamp("2026-12-08 06:00", tz="UTC"), nan, nan, nan, nan, nan, nan, nan, None, None,
         None, 0.05, 0.08],
        ["t1", "7", pd.Timestamp("2026-12-08 07:00", tz="UTC"), nan, 0.9, nan, nan, nan, nan, nan, None, None,
         None, nan, nan],  # a retrain_monitor run logs a drift share but is no drift report
    ]
    return pd.DataFrame(rows, columns=COLUMNS)


def test_drift_latest_is_the_newest_drift_run():
    latest = drift_latest(drift_table())
    assert latest["run_id"] == "d2" and latest["drift_share"] == 0.5 and latest["drifted_columns"] == 1
    assert latest["retrain"] is True and latest["started_at"] == "2026-12-08T06:00:00+01:00"
    assert latest["columns"] == [{"name": "temperature_2m", "score": 0.3, "drifted": True, "method": "wasserstein"}]
    assert latest["run_url"] == "https://mlflow.darker.dev/#/experiments/7/runs/d2"
    assert latest["report_url"] == latest["run_url"] + "/artifacts"


def with_retrain_runs(runs: list[tuple[str, str, str, str]]) -> pd.DataFrame:
    """drift_table() plus champion/challenger runs (run_id, reference_date, status, promoted); d2 is of 2026-12-08."""
    table = drift_table().assign(**{"tags.mlflow.runName": None, "status": "FINISHED",
                                    "params.reference_date": ["2026-12-01", "2026-12-08", "2026-12-08", "2026-12-08"]})
    start = pd.Timestamp("2026-12-08 07:01", tz="UTC")
    extra = pd.DataFrame([{"run_id": run_id, "experiment_id": "3", "start_time": start,
                           "tags.mlflow.runName": "champion_challenger", "params.reference_date": day,
                           "status": status, "params.promoted": promoted}
                          for run_id, day, status, promoted in runs])
    return pd.concat([table, extra], ignore_index=True)


def test_drift_latest_links_the_retrain_run_of_its_day():
    latest = drift_latest(with_retrain_runs([("c0", "2026-12-07", "FINISHED", "True"),
                                             ("c1", "2026-12-08", "FINISHED", "False")]))
    assert latest["retrain_run"] == {"run_url": "https://mlflow.darker.dev/#/experiments/3/runs/c1", "promoted": False}


@pytest.mark.parametrize("runs", [[], [("c0", "2026-12-07", "FINISHED", "True")],
                                  [("c1", "2026-12-08", "FAILED", "True")]])
def test_drift_latest_without_a_finished_retrain_that_day(runs):
    assert drift_latest(with_retrain_runs(runs))["retrain_run"] is None
    assert drift_latest(drift_table())["retrain_run"] is None  # older tables lack the columns


def test_drift_latest_without_drift_runs_is_none():
    assert drift_latest(pd.DataFrame()) is None
    assert drift_latest(drift_table().iloc[2:]) is None


def test_drift_history_is_oldest_first_with_the_other_kind_null():
    history = drift_history(drift_table())
    assert [h["run_id"] for h in history] == ["d1", "d2", "m1"]
    assert history[0]["drift_share"] == 0.0 and history[0]["model_mape_7d"] is None
    assert history[2]["drift_share"] is None and history[2]["model_mape_7d"] == 0.05
    assert history[2]["baseline_mape_7d"] == 0.08
    assert drift_history(pd.DataFrame()) == []
