import pandas as pd

from winterload.pipeline.evidence_charts import CHOSEN, TUNED_PARAMS, render

FOLDS = range(6)


def _runs() -> pd.DataFrame:
    def top(name, day, **values):
        return {"run_id": f"{name}-{day}", "tags.mlflow.runName": name, "tags.mlflow.parentRunId": None,
                "start_time": f"2026-12-{day:02d}T10:00:00Z", "params.reference_date": f"2026-12-{day:02d}",
                "experiment": "winterload/training"} | values

    rows = [top("tuning", 1, **{"params.trials": 3, "params.mode": "fixed_folds", "params.fold_count": 6,
                                "params.first_fold_start": "2024-07-30", "params.best_trial": 1,
                                "metrics.baseline_fold_mape": 0.087, "metrics.preliminary_validation_mape": 0.057,
                                "metrics.target_mape": 0.0512, "metrics.validation_mape": 0.054}
                             | {f"metrics.baseline_fold_{i}_mape": 0.08 for i in FOLDS})]
    for trial, state in enumerate(["complete", "complete", "pruned"]):
        mean = 0.07 - trial / 1000 if state == "complete" else None
        rows.append({"run_id": f"trial-{trial}", "tags.mlflow.parentRunId": "tuning-1", "params.trial": trial,
                     "tags.state": state, "metrics.mean_fold_mape": mean, "metrics.mean_fold_mape_so_far": 0.075,
                     "tags.pruned_after_folds": 2,
                     "start_time": "2026-12-01T10:00:00Z"}
                    | {f"metrics.fold_{i}_mape": 0.07 for i in FOLDS}
                    | {f"params.{name}": 0.5 + trial for name in TUNED_PARAMS})
    rows += [top("champion_challenger", day, **{"metrics.champion_mape": champion, "metrics.challenger_mape": 0.06,
                                                 "params.promoted": champion is None,
                                                 "params.settings_source": "preliminary",
                                                 "params.holdout_start": "2026-10-01"})
             for day, champion in ((2, None), (9, 0.05))]
    rows.append(top("retrain_monitor", 3, **{"metrics.model_mape_7d": 0.07, "metrics.baseline_mape_7d": 0.06,
                                             "metrics.drift_share": 0.6, "params.retrain": True,
                                             "metrics.threshold_mape_7d": 0.06,
                                             "params.retrain_reason": "mape+drift"}))
    rows.append(top("drift_report", 3, **{"metrics.drifted.hour": 1.0, "metrics.score.hour": 0.4,
                                          "params.method.hour": "Wasserstein distance (normed)",
                                          "metrics.drift_share": 0.6, "params.window_start": "2026-11-26",
                                          "params.window_end": "2026-12-03",
                                          "params.reference_kind": "champion_training_frame"}))
    rows.append(top("final_test", 4, **{"metrics.test_mape": 0.05, "metrics.baseline_test_mape": 0.08,
                                        "metrics.target_test_mape": 0.0512, "params.test_rows": 8760}))
    for study, chosen in CHOSEN.items():
        for variant, value in ((chosen, 0.067), ("other", 0.07)):
            rows.append(top(f"{study}: {variant}", 5, **{"experiment": "winterload/studies", "params.study": study,
                                                         "metrics.mean_mape": value}))
    rows.append(top("seasonal_models: winter", 5, **{"experiment": "winterload/studies", "params.season": "winter",
                                                      "params.study": "seasonal_models", "metrics.single_mape": 0.057,
                                                      "metrics.seasonal_mape": 0.055}))
    return pd.DataFrame(rows)


def test_every_chart_renders_from_complete_evidence(tmp_path):
    executions = pd.DataFrame({"flow": ["daily_forecast", "daily_forecast"], "trigger": ["daily", "manual"],
                               "scheduled_date": ["2026-12-01", ""], "started_at": ["2026-12-01T06:00:00Z"] * 2,
                               "state": ["SUCCESS", "FAILED"]})
    missing = pd.DataFrame({"flow": ["daily_monitoring"], "scheduled_date": ["2026-12-01"], "note": [""]})
    outputs = pd.DataFrame({"date": ["2026-12-01", "2026-12-02"], "energy_load_hours": [24, 24],
                            "forecasts_champion": [24, 0], "forecasts_challenger": [24, 0],
                            "forecasts_baseline": [24, 24]})

    written = render(_runs(), executions, missing, outputs, tmp_path)

    assert {path.stem for path in written} == {
        "schedule", "forecast_coverage", "tuning_trials", "tuning_folds", "tuning_params", "validation_gate",
        "champion_challenger", "monitoring", "drift_columns", "studies", "final_test"}


def test_no_mlflow_runs_still_draws_the_kestra_charts(tmp_path):
    executions = pd.DataFrame({"flow": ["daily_forecast"], "trigger": ["daily"], "scheduled_date": ["2026-12-01"],
                               "started_at": ["2026-12-01T06:00:00Z"], "state": ["SUCCESS"]})

    written = render(pd.DataFrame(), executions, pd.DataFrame(), pd.DataFrame(), tmp_path)

    assert [path.stem for path in written] == ["schedule"]
