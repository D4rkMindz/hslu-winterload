# Winterload: how the system works

This document explains the whole project in diagrams: what runs where, what data is stored and how it is
related, how a row of training data is built, and exactly what each experiment does. It is written for the
reviewers and for anyone who has to run or change the project. The other documents go deeper on single points:

| Document | Holds |
|---|---|
| `docs/proposal.pdf` | The goal, the success criterion, the plan |
| `docs/ms2_summary.pdf`, `docs/ms3_summary.pdf` | What changed per milestone, the answers to the review points |
| `README.md` | How to set up and run everything, the settings |
| `docs/runs/` | Evidence that the scheduled flows ran: Kestra executions, logs, MLflow runs |
| `notebooks/` | The studies behind single decisions (weather run, feature groups, replay of a season) |

The diagrams are Mermaid sources in `docs/diagrams/*.mmd`; the charts in [section 9](#9-charts-from-the-runs) are
drawn from the committed evidence in `docs/runs`. `make charts` renders both into `docs/media/diagrams` and
`docs/media/runs`. Edit a source, run `make charts`, commit both.

## Contents

1. [The task in numbers](#1-the-task-in-numbers)
2. [System overview](#2-system-overview)
3. [Where things run](#3-where-things-run)
4. [One day in production](#4-one-day-in-production)
5. [Data model (ERM)](#5-data-model-erm)
6. [How the data is handled](#6-how-the-data-is-handled)
7. [Time splits: what may see what](#7-time-splits-what-may-see-what)
8. [Experiments and lifecycle, step by step](#8-experiments-and-lifecycle-step-by-step)
9. [Charts from the runs](#9-charts-from-the-runs)
10. [Guards against leakage and unfair comparisons](#10-guards-against-leakage-and-unfair-comparisons)
11. [Code layout](#11-code-layout)
12. [Questions reviewers ask](#12-questions-reviewers-ask)

## 1. The task in numbers

Every day at 08:00 Zurich time, forecast the Swiss electricity load for each hour of the next day (D+1).

| | Value | Source |
|---|---|---|
| Target | Hourly Swiss system load in MW, ENTSO-E "actual total load" for bidding zone `10YCH-SWISSGRIDZ` | `source/entso_e.py` |
| Issue time | 08:00 Europe/Zurich on D-1, for the 23, 24 or 25 local hours of D | `forecast/inference.py` |
| Model | LightGBM regressor, one model for all hours and seasons | `forecast/model/preliminary.py` |
| Baseline | Seasonal naive: the load of the same hour one week earlier (168h lag) | `forecast/model/baseline.py` |
| Metric | MAPE (mean absolute percentage error); MAE in MW as a second number, both from scikit-learn | `sklearn.metrics` |
| Success criterion | MAPE <= 5.12% on the held-out year, 10% below the untuned model's 5.68% on VALIDATION | `forecast/lifecycle/final_test.py` |
| Data | Load from 2022-01-01; weather forecasts from 2024-03-16, which sets the real start of training | `forecast/features/dataset.py` |
| Held-out year | 2025-09-23 to 2026-09-23 (8,760 UTC hours, 8,736 with weather), read once by the final test on 29.12.2026: MAPE 5.58%, target missed, baseline 7.12% | `forecast/evaluation/splits.py` |

## 2. System overview

Three pipelines (features, training, inference) and a monitoring stage share one code base and one Docker image.
Kestra starts each of them as a CLI call (`winterload -p <stage>`).

![System overview](media/diagrams/system_overview.svg)

The older drawing `docs/media/system_design.svg` shows the same system with the CI and image path.

## 3. Where things run

![Where things run](media/diagrams/deployment.svg)

Locally, `docker compose` runs the same pieces: Kestra, MLflow, SeaweedFS and the image. With
`BIGQUERY_DATASET=winterload_dev` and the local MLflow, local runs never write into production (README,
"Local runs stay out of production").

### The public UI

![Public UI](media/diagrams/ui.svg)

winterload.darker.dev shows the story, the forecasts and the champion's health to anyone, without a login. The browser
only talks to the Nuxt server, which forwards `/api/...` to a FastAPI app. That app reads BigQuery through the same
repositories as the pipelines, with a service account that can only read, and MLflow through the public
`mlflow.darker.dev` without credentials. Its answers are cached for ten minutes. The caches are filled at start and
every 30 minutes, and an expired read up to 6 hours old is served while it refreshes. The edge nginx limits `/api/` to
30 requests a minute per IP. Google Analytics loads only after the visitor consents.

## 4. One day in production

![One day in production](media/diagrams/daily_sequence.svg)

Why 07:00 and 08:00: the forecast is issued at 08:00, so the data fetch and the inference run before it. The
monitoring scores the days that already have realised load.

## 5. Data model (ERM)

Four stores hold the data. The offline store holds features and forecasts, MLflow holds runs and models, the
result store holds what notebooks and monitoring measured, and git holds the evidence and the tuned settings.

![Data model (ERM)](media/diagrams/data_model.svg)

How to read it:

| Table | Grain | Written by | Write rule | Read by |
|---|---|---|---|---|
| `energy_load` | one hour, one zone | `features.energy.backfill` | one partition per day, replaced as a whole (`-f` re-fetches) | `LoadRepository` |
| `weather_forecast` | one hour, one city | `features.forecast.backfill` | one partition per day; a published run never changes, so no `-f` | `WeatherRepository.forecast` |
| `weather_measurements` | one hour, one city, one model | `features.weather.backfill` | one partition per day, `-f` re-fetches | notebooks (scores weather forecasts against ERA5) |
| `winterload_forecasts` | one hour, one model role, one run | inference | append only | monitoring, evidence, the view |
| `winterload_forecast_runs` | one inference run | inference | append only, written after its forecasts | monitoring, evidence, the view |
| `winterload_forecasts_latest` (view) | one hour, role, model version | BigQuery view | newest run wins | dashboards, ad-hoc SQL |
| `_markers` | one key | final test guard | newest row per key wins | final test, tuning, champion/challenger |
| MLflow runs, models, aliases | one run / version | training, tuning, monitoring, studies | append; aliases move | inference, champion/challenger, final test |
| Result store CSVs | one measurement | notebooks, `publication_probe`, `drift_report` | replace or append the CSV | notebooks |
| `docs/runs/*.csv` | one execution / run / day | `make evidence` | regenerated | `make charts`, reviewers |

Three relations need a word:

- **A forecast never points at a model by alias.** `model_id` stores the registry version (`winterload-load-forecast/7`),
  so a forecast keeps naming the model that made it after the alias moves. `model_role` says which alias it was
  loaded through at the time.
- **Forecast scores join on the hour.** Monitoring joins `winterload_forecasts.prediction_time` to
  `energy_load.event_timestamp`, and only counts forecasts of runs with `run_type = scheduled`: a manual rerun after
  the load is known can't improve the score.
- **The marker is the audit trail of the test year.** `final_test_year_access` records every read. Its existence also
  switches training and drift to their after-the-test rules (section 7).

## 6. How the data is handled

### 6.1 From the source to the store

| Source | What | Published | Revised | Checks |
|---|---|---|---|---|
| ENTSO-E | Realised Swiss load, hourly, UTC days | hours later, sometimes days | yes, even months later, see [load_sources.md](load_sources.md) | rows outside 2,000 to 15,000 MW are dropped and logged; a final day (2+ days old) with fewer than 24 hours or a dropped hour fails the task; broken days inside those bounds, stuck readings and spikes included, are dropped on read; a forced re-fetch never leaves a day with fewer valid hours |
| Open-Meteo Single Runs | One ECMWF IFS run per target day: 18 UTC of D-2 (12 UTC before 2024-08-06) | about 6h after the run | never | a final day needs 4 cities x its local hours |
| Open-Meteo Historical Forecast / Archive | ECMWF short-lead weather and ERA5 reanalysis, both in `weather_measurements` | ERA5 lags by days (empty rows until then) | ERA5 fills in, hence `-f` | scores the weather forecasts in the notebooks, never a model input |

Every backfill writes one day at a time. A day is one partition (BigQuery, `backfill_day`) or one Parquet file (S3),
and writing it again replaces it in one step. So a backfill can stop and resume, and re-fetching the last 7 days
every morning is safe. `weekly_training` also re-fetches the load of 60 to 8 days ago, because of the late
corrections, and a forced re-fetch logs days that changed by more than 1%. A failing day is retried twice, 30 s apart, then rejected; the task fails and Kestra mails.

The weather run choice is the subtle part. On 2026-10-31, Open-Meteo published the 00 UTC run at 06:51 UTC, which
misses 08:00 Zurich in summer (06:00 UTC). The 18 UTC run of D-2 is always out by about 00:30 UTC. The forecast
features therefore have lead times of 28 to 52 hours, in training exactly as in production
(`notebooks/benchmark/weather_run_choice.ipynb` measures the cost: 0.14 C of temperature error in February).

### 6.2 From the store to a model row

![From the store to a model row](media/diagrams/feature_assembly.svg)

One training row, with all 12 inputs and the target:

| Column | Example | Note |
|---|---|---|
| `event_timestamp` | 2025-01-15 17:00 UTC | the hour forecast (18:00 Zurich) |
| `quantity` | 9,850 | target, MW |
| `load_lag_48h`, `load_lag_72h`, `load_lag_168h` | 9,710 / 9,640 / 9,900 | the 168h lag is also the baseline forecast |
| `temperature_2m`, `cloud_cover`, `shortwave_radiation` | -1.2 / 85 / 0 | forecast of the run 18 UTC on D-2, mean of 4 cities |
| `hour`, `day_of_week`, `month`, `is_weekend` | 18 / 2 / 1 / 0 | Zurich local time |
| `holiday_share_ch` | 0.0 | share of Swiss residents whose canton has a public holiday |

The repositories are the only code that reads the stores (`tests/test_architecture.py` enforces it). Training,
tuning, the final test, monitoring and the notebooks all build their frames through `load_dataframe`, so a row
means the same in every experiment. Feast holds the feature view definitions (`feature_repo/definitions.py`);
the pipelines read the tables directly instead of through Feast's point-in-time join, because the weather run
rule above already fixes what was known when.

### 6.3 What is known at the issue time

![What is known at the issue time](media/diagrams/issue_time.svg)

The 24h lag would be the hour on D-1, which is not published at 08:00 on D-1, so the shortest lag is 48h. At 07:00
even the 48h lag of D's evening hours is sometimes missing. Inference then takes the load of one to four weeks earlier
and logs a warning. It skips an hour only if those readings or the weather are missing too, fails the run with an
alert mail, and a rerun later fills it. Training has no such fallback.

## 7. Time splits: what may see what

![Time splits](media/diagrams/time_splits.svg)

| Window | Dates | Used by | Rule in the code |
|---|---|---|---|
| TRAIN | 2022-01-01 to 2025-07-01; rows start 2024-03-16 (11,329 hours) | tuning folds, the untuned and tuned models of the gate | `splits.TRAIN_START/END` |
| VALIDATION | 2025-07-01 to 2025-09-23 | the gate only: scored twice per tuning run (defaults, best trial) | `splits.VALIDATION_*` |
| TEST | 2025-09-23 to 2026-09-23 | the final test, once | `splits.TEST_*`, `final_test_guard` |
| Tuning folds | 6 x 8 weeks at the end of the history | Optuna trials | `feature_study.chronological_folds` (`TimeSeriesSplit`) |
| Champion/challenger holdout | the 8 weeks before the run date | both models' score | `splits.champion_challenger_holdout`, `None` while it would overlap TEST |
| Live training data | everything before the holdout, minus TEST until the final test ran | challenger, serving refit | `splits.training_windows` |
| Monitoring window | the 7 days before the run date | MAPE trigger, drift | `retrain_trigger.monitoring_window` |
| Drift reference | the same weeks (52 weeks apart) of every year the champion trained on, 3 weeks wider on both sides; after the final test the same weeks 52 weeks earlier, equally wider | drift | `retrain_trigger.drift_reference` |

The first champion/challenger run that may score a holdout is on 2026-11-18 (TEST end + 8 weeks); before that the
stage logs that it skipped.

## 8. Experiments and lifecycle, step by step

Every run logs to MLflow (ml.darker.dev) with the commit of its code as tag `git_sha` (from the image, else from git
with `-dirty` for changed tracked files), the parameters, the metrics and
the schema and digest of each data frame it used (`DATASET_INPUT` in the ERM). The rows stay in the store.

| Experiment | Run | Params | Metrics | Tags, artifacts |
|---|---|---|---|---|
| `winterload/studies` | one per study variant | `study`, variant settings | `mean_mape`, `mean_mae`, per-season MAPEs | |
| `winterload/tuning` | `tuning` (parent) | `mode`, `trials`, `seed`, `fold_count`, history range, `best_*`, `best_trial` | `baseline_fold_*_mape`, `preliminary_validation_mape`, `target_mape`, `best_fold_mape`, `validation_mape`, trial counts | `gate_passed`; `tuned_settings.py` |
| `winterload/tuning` | `trial-NNN` (nested) | the trial's 9 settings, `trial` | `fold_0..5_mape`, `mean_fold_mape` or `mean_fold_mape_so_far` | `state` complete/pruned, `pruned_after_folds` |
| `winterload/training` | `champion_challenger` | `reference_date`, `holdout_start`, `promoted`, `settings_source`, LightGBM params | `champion_mape`, `challenger_mape`, `baseline_mape`, `refit_in_sample_mape`, `holdout_rows` | `data_gate`, `serving_train_sha256`; `training_data/serving_train.parquet`; registered model versions |
| `winterload/training` | `final_test` | `tuning_run_id`, `train_rows`, `test_rows`, settings | `test_mape`, `test_mae`, `baseline_test_*`, `target_test_mape` | `target_met`, `validation_gate_met`; `test_mape_by_month.json`, the model |
| `winterload/monitoring` | `retrain_monitor` | `reference_date`, `rows`, `retrain`, `mape_trigger`, `drift_trigger`, `retrain_reason` | `model_mape_7d`, `baseline_mape_7d`, `threshold_mape_7d`, `drift_share` | |
| `winterload/monitoring` | `drift_report` | windows, reference kind, `method.<column>` | `drift_share`, `score.<column>`, `drifted.<column>` | `drift_detected`; `drift_report.html`, `drift_report.json` |

### 8.1 Feature study (notebook, before tuning)

`notebooks/training/feature_study.ipynb` decides the inputs on the same six 8-week folds that tuning uses, all
inside the data before the test year. It compares the feature groups (load lags, calendar, weather and their
combinations), four ways to encode holidays, equal against population weights for the four cities, early stopping
against the default 100 trees, and one model per season against one for the whole year. The kept variants are
the inputs in section 6.2. Results: chart `studies.png`.

### 8.2 Tuning

![Tuning](media/diagrams/tuning.svg)

Search space (`forecast/evaluation/tuning.py`):

| Setting | Range | Scale | Default (trial 0) | Committed (run d249a49) |
|---|---|---|---|---|
| `n_estimators` | 100 to 2,000 | log | 100 | 476 |
| `learning_rate` | 0.01 to 0.3 | log | 0.1 | 0.0127 |
| `num_leaves` | 15 to 255 | log | 31 | 32 |
| `min_child_samples` | 5 to 200 | log | 20 | 14 |
| `subsample` (bagging every iteration) | 0.5 to 1.0 | linear | 1.0 | 0.627 |
| `colsample_bytree` | 0.5 to 1.0 | linear | 1.0 | 0.723 |
| `reg_lambda` | 0.001 to 10 | log | 0 (search starts at 0.001) | 0.955 |
| `max_depth` | fixed at -1 | | -1 | -1 |

Why VALIDATION scores only twice: if trials were ranked on VALIDATION, the search would fit VALIDATION and the gate
would measure nothing. Trials rank on the folds; VALIDATION judges the one result.

Why a missed gate does not block the final test (MS3 review C2): a blocking gate invites tuning until it passes,
which turns VALIDATION into a tuning set, and could leave the success criterion unmeasured. The final test checks
that the committed settings come from a run that scored the gate, and records whether it met it.

### 8.3 Final test

![Final test](media/diagrams/final_test.svg)

### 8.4 Champion/challenger (weekly, and on a retrain trigger)

![Champion/challenger](media/diagrams/champion_challenger.svg)

The champion is scored through `@champion_eval`, a copy that stopped at its own cutoff, so it never scores hours it
trained on. The challenger must be 3% better, relative to the champion (`MIN_IMPROVEMENT`); anything closer keeps the
champion. The serving copy (`@champion`) is refit on all data each time, so a kept champion still learns the latest
weeks. The seasonal-naive baseline is scored on the same holdout (`baseline_mape`).

The data gate (`forecast/lifecycle/data_gate.py`) blocks a run if a final day of the last 7 days misses more than 3
hours (a rejected day counts as missing), or the refit scores worse on the holdout than the winner. Then nothing is
registered, the serving version stays, the run is tagged `data_gate=blocked`, and the execution ends in `WARNING` and
mails. A blocked run does not stop a retry within 20 hours.

### 8.5 Daily monitoring and the retrain triggers

![Retrain monitor](media/diagrams/retrain_monitor.svg)

Why the ratio 1.0: the baseline's MAPE moves between 4.6% and 10.8% by month, so a fixed threshold means something
different in each season. Ratio 0.9 fired on the summer average of the replayed season; 1.0 fires only when the
model loses to the baseline (MS2 point B1, `notebooks/backtest/replay.ipynb`). A retrain that doesn't help changes
nothing, because champion/challenger only promotes a challenger that is 3% better.

### 8.6 Model lifecycle

![Model lifecycle](media/diagrams/model_lifecycle.svg)

| Alias | Points at | Used by |
|---|---|---|
| `champion_eval` | the winner as it was fit, up to its holdout start (tag `training_end`) | the next comparison; the drift reference |
| `champion` | the winner's settings refit on all data | inference (role `champion`) |
| `challenger` | the latest loser refit on all data, or the champion's version after a promotion | inference (role `challenger`) |

## 9. Charts from the runs

All charts come from `docs/runs/mlflow_runs.csv`, `executions.csv`, `missing_runs.csv` and `outputs.csv`, drawn
by `src/winterload/pipeline/evidence_charts.py`. Redraw them with `make charts` (no server needed), or export and
redraw in one go with `make evidence`. A chart whose runs don't exist yet (the final test) is left out.

### The schedule ran

![Triggered Kestra runs](media/runs/schedule.png)

One square per flow and scheduled day, coloured by the last attempt's state. A white square is a run the schedule
promised and Kestra didn't start (`missing_runs.csv`; monitoring doesn't catch up by design). Green means the Kestra
execution succeeded, not that it produced a forecast: see the next chart. The red tuning square is a monthly trigger
the tuning flow had on 01.12; tuning is manual now.

![Forecasts stored per day](media/runs/forecast_coverage.png)

What the scheduled runs left in the store per Zurich day: the hours of realised load and, per model role, the hours
with a forecast from a scheduled inference run. No scheduled forecast exists up to 03.12: until then the image on
atc ran a placeholder inference step (log line `INFERENCE: TODO`). The inference stage of section 8 reached atc on
03.12, and its two runs that day were manual. For 17.11, `outputs.csv` counts only 2 load hours; the C1 cleanup on
03.12 dropped 3 hours of that day, so the rest of the gap has another cause, not yet looked into.

### Feature study

![Feature study](media/runs/studies.png)

The blue bar is the variant the model uses. Each value is the mean MAPE over six 8-week folds before the test year.

### Tuning

![Tuning trials](media/runs/tuning_trials.png)

The committed tuning run. Each dot is a trial that ran all six folds, the line is the best mean so far, the gray
horizontal line the seasonal-naive baseline on the same folds. The other three tuning runs used the same seed and
folds, so their first trials are identical; their best-so-far lines (thin, gray) lie under the blue one. Pruned
trials sit in the strip below with the number of folds they ran. Their running mean is not shown: it covers only
the first folds, which are harder than the average (next chart), so it would look worse than the trial was.

![Per fold](media/runs/tuning_folds.png)

The committed run per fold. Fold 2 (autumn 2024) is the hardest for all three; the tuned model gains most in the
first folds.

![Search space](media/runs/tuning_params.png)

Each completed trial's value of one setting against its score, for the committed run. A flat cloud means the
setting barely matters in that range. One trial at 7.8% sits on the top edge, so it doesn't squash the axis.
The search gained little: 7.08% for the defaults, 6.89% for the best trial.

![Validation gate](media/runs/validation_gate.png)

Every tuning run scored the gate: the untuned model's VALIDATION MAPE (gray), the target 10% below it (black tick),
and the tuned model (blue).

### Live retraining and monitoring

![Champion/challenger](media/runs/champion_challenger.png)

One row per comparison: the champion (blue, scored through `@champion_eval`) and the challenger (orange) on the same
8-week holdout. The two comparisons of 19.11 both found no champion yet: the first ran in the legacy experiment
`winterload`, the second in `winterload/training`. All holdouts before 03.12 contain the stuck readings of 17.11.

![Monitoring](media/runs/monitoring.png)

The retrain monitor's 7-day MAPEs and the threshold it logged. All these runs came from the image before commit
`390f25c` reached atc on 03.12: they scored `@champion_eval` on the window themselves, because no forecasts were
stored, and used the old ratio 0.9 (the step line lies at 90% of the baseline). The runs of 19.11 and 20.11 include
the stuck readings of 17.11 and sit on the top edge. There are no runs from 21.11 to 26.11: the monitor skips a
window with fewer than 120 hours.

![Drift per column](media/runs/drift_columns.png)

The latest drift report, one bar per monitored column, sorted by distance (Wasserstein for numbers, Jensen-Shannon
for categories). Blue columns failed Evidently's per-column test. The chart shows the report of the old check, which compared a November
week with all seasons. Since MS4 the reference is the same season, see section 12.

### Final test

After the final test has run, `make evidence` draws `media/runs/final_test.png` (model, baseline and target on the
held-out year); embed it here then.

## 10. Guards against leakage and unfair comparisons

| Risk | Guard | Where | Test |
|---|---|---|---|
| Weather the forecaster couldn't have had at 08:00 | only the 18 UTC run of D-2, its lead time stored per row | `dataset.weather_run`, `weather_forecast_backfill` | `test_dataset.py` |
| Load not yet published at 08:00 | shortest lag 48h | `dataset.LAG_HOURS` | `test_dataset.py` |
| Observed weather as an input | `weather_measurements` is not a model input; Feast filters it to one model | `definitions.py`, `training_frame` | `test_weather.py` |
| Tuning on the test year | folds end at TRAIN_END; VALIDATION scores only the defaults and the best trial | `pipeline/training/tuning.py` | `test_tuning.py`, `test_tracking.py` |
| Reading the test year twice | access marker, policy refuses a second read | `final_test_guard`, `test_year_access` | `test_test_year_access.py` |
| Testing settings that no gate saw | final test checks the run and the exact settings | `lifecycle/final_test.FinalTestGate` | `test_final_test.py` |
| Live scores on the test year | holdout and monitoring return `None` while they overlap it; live training skips it | `splits`, `retrain_trigger` | `test_splits.py`, `test_retrain_trigger.py` |
| Champion scored on hours it trained on | scored through `@champion_eval`, which stops at its own cutoff | `champion_challenger` | none yet |
| Models scored on different hours | champion and challenger score the same holdout frame; monitoring drops hours without all three values | `champion_challenger`, `retrain_monitor` | `test_retrain_monitor.py` |
| A manual rerun improving the live score | monitoring reads only `run_type = scheduled` | `ForecastRepository.scheduled` | `test_forecast.py` |
| Broken source readings | 2,000 to 15,000 MW, at ingestion and again on every read | `completeness.implausible_load`, `LoadRepository` | `test_completeness.py`, `test_load.py` |
| Broken days inside the bounds (from November 2026) | on read, whole days: the day's load outside 0.7 to 1.3 of the same hours a year earlier, an hour below 0.55 of it, or an hour-to-hour jump above 50%; public holidays exempt from these. A run of 4 or more equal hours (`STUCK_HOURS`) or an hour more than 2,000 MW away from both neighbours (`MAX_SPIKE_MW`) rejects the day, holidays included | `completeness.implausible_days`, `LoadRepository` | `test_completeness.py`, `test_load.py` |
| A broken newest load reaching the served model | data gate: nothing registered, serving version stays | `lifecycle/data_gate`, `champion_challenger` | `test_data_gate.py` |
| Data access that bypasses the rules | only `repository/` reads stores; notebooks never call APIs or read CSVs | `tests/test_architecture.py` | itself |

## 11. Code layout

![Code layout](media/diagrams/code_layout.svg)

`forecast/` decides, `pipeline/` does. A policy such as "promote if the challenger is better" or "the holdout may not
touch the test year" lives in `forecast/` as a pure function with unit tests; the pipeline loads the data, calls it,
and logs the result.

### Commits

- Every commit is signed with the maintainer's SSH key (`commit.gpgsign = true`, `gpg.format = ssh`), so GitHub
  shows it as Verified. An unsigned commit is not pushed: sign it again first
  (`git commit --amend --no-edit -S` for the last one).
- Commits made with an AI assistant carry no assistant signature, author or `Co-Authored-By` trailer, unless the
  maintainer explicitly allows it for that one commit. The author is always the maintainer.

## 12. Questions reviewers ask

**Where do I see that the system ran on its own?** `docs/runs/executions.csv` and the logs next to it, chart
`schedule.png`. Every Kestra execution since 2026-11-06 is listed with its state; `missing_runs.csv` lists the
scheduled runs that didn't happen.

**How do I reproduce a number?** Each MLflow run carries the code commit (`git_sha`), its parameters and the
digest of each data frame. A comparison also stores the rows of the serving model with their SHA-256. Check out the commit and run the same stage with the same reference date, e.g.
`uv run winterload -p training` with a fixed `reference_date`, against a copy of the store (`make dev-data`).

**Why train only from 2024-03-16 when the load goes back to 2022?** The Single Runs archive starts on 2024-03-14.
Older weather would come from a different source with a different error, so training would not match production.

**Why not use the observed weather, it is better?** It doesn't exist at 08:00 on D-1. The model learns from the
forecast it will get, with the forecast's error.

**Why did the tuning gate miss, and is that a problem?** The tuned model reached 5.43 to 5.45% on VALIDATION against
a target of 5.12% in all four runs (chart `validation_gate.png`). The target asks for 10% better than LightGBM's
defaults; tuning gained about 4%. The final test still measures the success criterion on the held-out year, and
records that the gate was missed.

**Why are the live holdout and monitoring MAPEs so high in November 2026?** Partly a broken source: ENTSO-E
reported 24,781 MW for hours on 2026-11-17, about twice the real load. Those hours put the 7-day MAPE of the
monitoring runs of 19.11 and 20.11 at 93% and 111% and the holdout MAPEs up to 30.11 at 18 to 21%. Since MS3 review C1,
readings above 15,000 MW are dropped at ingestion and on every read; the runs from before the fix stay in MLflow as
they were. The comparison of 03.12 ran after the fix and still scored 13% on its holdout, against about 6% on the
folds before the test year. The seasonal-naive baseline shows the same gap: 23 to 31% in the monitoring runs from
27.11 to 03.12, against 8.7% on the folds (chart `monitoring.png`; these runs scored `@champion_eval` directly,
see the caption there). A gap the baseline shares points at the live load
data more than at the model. On 14.12 it was traced to the source again: from 03.11 whole days run 30% low or up to
80% high inside the bounds, with hours of 2,000 to 4,000 MW and up to 13,300 MW. On 14.12.2026 Energy-Charts showed
the same values. By 28.12.2026 both sources showed plausible values for October and November, see
[load_sources.md](load_sources.md).
14 of the 82 live days to 13.12 are broken; the test year as stored has none. Since then `completeness.implausible_days`
drops such days on every read (whole days, against the same hours a year earlier, public holidays exempt; stuck runs
and spikes reject a day on holidays too).

**Why does a challenger with tuned settings only replace the champion if it wins by 3%?** The tuned settings won on the
folds before the test year, not necessarily on the current season. The holdout decides on the hours that matter now.

**Why is drift compared with the champion's training data and not with last year?** The same weeks last year lie in
the test year, which stays closed until the final test. After the final test the reference switches to last year.

**When does a column count as drifted?** When its week lies one standard deviation of the reference away (normed
Wasserstein distance, `drift.DRIFT_DISTANCE`). Evidently's defaults flagged nearly every healthy week. The limit was set on
129 weeks before the test year (`notebooks/monitoring/drift_calibration.ipynb`):

| Week | Alarms at the limit of 1.0 |
|---|---|
| healthy | 4 of 129 (winter: 1 of 34) |
| load 30% low | 129 of 129 |
| load 30% high | 123 of 129 |
| load stuck at one value | 129 of 129 |
| load 15% high | 44 of 129 |

The window of 19.11.2026 now has a share of 0% (0 of 7 columns) instead of 83%, measured on ENTSO-E's values of
28.12.2026. On the values stored then it can't be measured: the plausibility check rejects every day of that window, and the
monitor skips it with a `WARNING`. Broken readings are the job of that check, not of drift: unfiltered, only 2 of the 7
columns of that week would drift.
