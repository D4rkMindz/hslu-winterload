import datetime as dt

import pandas as pd

from winterload.repository.forecast import FORECAST_TABLE, RUN_TABLE, ForecastRepository


class ReadStorage:
    def __init__(self, runs, forecasts):
        self.tables = {RUN_TABLE: runs, FORECAST_TABLE: forecasts}

    def read_appended(self, table, column, start, end):
        return self.tables[table].copy()


def _run(run_id, started, target, run_type="scheduled"):
    return {"id": run_id, "started_at": pd.Timestamp(started, tz="UTC"),
            "completed_at": pd.Timestamp(started, tz="UTC") + pd.Timedelta(minutes=1),
            "target_day": target, "run_type": run_type, "kestra_execution_id": None}


def _rows(run_id, role, count, first="2026-12-09 23:00", model_id="m/1"):
    times = pd.date_range(first, periods=count, freq="h", tz="UTC")
    return pd.DataFrame({"id": [f"{run_id}{role}{i}" for i in range(count)], "prediction_time": times,
                         "model_id": model_id, "model_role": role, "result": 1.0, "run_id": run_id})


def _repository():
    runs = pd.DataFrame([_run("r2", "2026-12-09 06:00", dt.date(2026, 12, 10)),
                         _run("r1", "2026-12-08 06:00", dt.date(2026, 12, 9), "manual")])
    forecasts = pd.concat([_rows("r2", "champion", 22), _rows("r2", "baseline", 24),
                           _rows("r2", "champion", 22), _rows("r1", "champion", 3)], ignore_index=True)
    return ForecastRepository(ReadStorage(runs, forecasts))


def test_runs_count_distinct_hours_per_role_oldest_first():
    table = _repository().runs(dt.date(2026, 12, 1), dt.date(2026, 12, 11))
    assert list(table["id"]) == ["r1", "r2"]
    assert list(table["rows_champion"]) == [3, 22]  # r2's duplicated champion rows count once
    assert list(table["rows_baseline"]) == [0, 24] and list(table["rows_challenger"]) == [0, 0]


def test_runs_without_any_run_is_empty_with_columns():
    table = ForecastRepository(ReadStorage(pd.DataFrame(), pd.DataFrame())).runs(dt.date(2026, 12, 1),
                                                                                  dt.date(2026, 12, 2))
    assert table.empty and {"id", "target_day", "rows_champion", "rows_baseline"} <= set(table.columns)


def test_rows_carry_the_run_columns():
    table = _repository().rows(dt.date(2026, 12, 9), dt.date(2026, 12, 11))
    assert list(table.columns) == ["prediction_time", "model_role", "model_id", "result", "run_id", "started_at",
                                   "run_type"]
    assert set(table.loc[table["run_id"] == "r1", "run_type"]) == {"manual"}
    assert str(table["prediction_time"].dt.tz) == "UTC"


def test_rows_without_forecasts_is_empty():
    runs = pd.DataFrame([_run("r1", "2026-12-08 06:00", dt.date(2026, 12, 9))])
    assert ForecastRepository(ReadStorage(runs, pd.DataFrame())).rows(dt.date(2026, 12, 9),
                                                                       dt.date(2026, 12, 10)).empty
