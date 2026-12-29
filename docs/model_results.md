# Model results: every model, every score

All models and every score they got, grouped by the data they were scored on. MAPE first, MAE in MW where it was
measured (a dash where it was not). As of 14.12.2026, section 1 as of 29.12.2026. Sources: the MLflow export in `docs/runs/mlflow_runs.csv`
(runs up to 03.12), the MS2 and MS3 summaries, and a re-run on 14.12 where marked.

Slide 14 (`docs/media/slides/14_all_scores.png`) shows the main rows at a glance.

## The models

| Model | What it is | Where it is used |
|---|---|---|
| Seasonal-naive baseline | The load at the same hour one week earlier (`load_lag_168h`) | Everywhere as the bar to beat; the retrain trigger; the live `baseline` role |
| 48 h persistence | The load 48 hours earlier | Only as a second baseline in the proposal |
| Untuned LightGBM | LightGBM defaults (`PRELIMINARY_SETTINGS`): 100 trees, learning rate 0.1, 31 leaves | Feature studies; its VALIDATION score set the target |
| Tuned LightGBM | `TUNED_SETTINGS` from tuning run `d249a496`: 476 trees, learning rate 0.0127, 32 leaves, 14 rows per leaf, row sample 0.63, column sample 0.72, L2 0.95 | Weekly training, champion/challenger, live forecasts |
| Champion, challenger, champion_eval | The tuned LightGBM, retrained weekly, as registry versions (`winterload-load-forecast/N`) | Live: v10 served 05.–07.12, v12 08.–13.12, v14 from 14.12 |
| Study variants | Feature groups, holiday encodings, weather weights, early stopping, one model per season | Section 3 and 5; none replaced the main model |

Every LightGBM uses the same 11 features: calendar (`hour`, `day_of_week`, `month`, `is_weekend`, `holiday_share_ch`),
load lags (48, 72 and 168 hours) and weather (`temperature_2m`, `cloud_cover`, `shortwave_radiation`, mean of 4
cities, from the 18 UTC run of D-2).

## The data sets

| Set | Period | Hours | Read by |
|---|---|---|---|
| TRAIN | 16.03.2024–30.06.2025 | 11,065 | Training, feature studies, tuning folds |
| VALIDATION | 01.07.–22.09.2025 | 1,872 | The untuned model once (sets the target), the best tuning trial once per run |
| TEST | 23.09.2025–22.09.2026 | 8,760 (8,736 scored) | Once, by `final_test` on 29.12.2026 |
| Live | from 23.09.2026 | growing | Weekly training (minus the test year), champion/challenger holdout, monitoring |

## 1. Test year (final test, read once)

**The target is missed: 5.58% against 5.12%.** The model beats the baseline by 22%, and in every month. MLflow run
`9100cac4a1554bc8ad785d9846f57264`, 29.12.2026, commit `8522c2d`. It scores 8,736 of the 8,760 hours: the archive has no
complete weather run for 24.06.2026.

| Model | MAPE | MAE |
|---|---|---|
| **Tuned LightGBM** | **5.58%** | 402 MW |
| Seasonal-naive baseline | 7.12% | 511 MW |
| **Target** | **≤ 5.12%** | |

By month (MAPE, model against baseline):

| Period | Hours | Model | Baseline |
|---|---|---|---|
| 09.2025 (from 23.09.) | 192 | 3.98% | 5.40% |
| 10.2025 | 744 | 4.54% | 5.73% |
| 11.2025 | 720 | 4.38% | 7.45% |
| 12.2025 | 744 | 5.16% | 5.46% |
| 01.2026 | 744 | 4.68% | 7.35% |
| 02.2026 | 672 | 4.58% | 6.43% |
| 03.2026 | 744 | 4.33% | 5.18% |
| 04.2026 | 720 | 5.81% | 8.83% |
| 05.2026 | 744 | 7.84% | 9.76% |
| 06.2026 | 696 | 6.17% | 6.82% |
| 07.2026 | 744 | 6.78% | 7.90% |
| 08.2026 | 744 | 6.74% | 7.81% |
| 09.2026 (to 22.09.) | 528 | 6.56% | 7.21% |
| November to February | 2,880 | 4.71% | 6.67% |
| April to September 2026 | 4,176 | 6.66% | 8.11% |

The split by month was looked at after the test. The target covers the whole year, so a good winter doesn't meet it.
One winter also says little: the two tuning folds of the winter before had 4.69% and 10.96% (section 4).

Earlier numbers for this year, from the proposal and MS1, on earlier load data:

| Model | MAPE | MAE |
|---|---|---|
| Seasonal-naive baseline | 7.6% | 590 MW |
| 48 h persistence | 9.2% | – |
| Untuned LightGBM, old weather source | 6.15% | – |

The baseline moved from 7.6% to 7.12%: the proposal names Energy-Charts as its source, and the final test uses ENTSO-E's
values as stored in October 2026.

The 6.15% is from MS1, before the guard existed and before the weather fix: that source used runs that were not
published at 08:00. It is not comparable to anything now (defence question 2.2b).

## 2. VALIDATION (summer 2025)

Trained on TRAIN, scored on 1,872 hours.

| Model | MAPE | MAE |
|---|---|---|
| Seasonal-naive baseline | 6.28% | 404 MW |
| 48 h persistence | 8.36% | 527 MW |
| Untuned LightGBM, as logged (sets the target) | 5.68% | – |
| Untuned LightGBM, re-run 14.12 | 5.60% | 368 MW |
| Tuned LightGBM | 5.45% | 359 MW |
| **Target** (10% below 5.68%) | **5.12%** | |

The baselines and the 14.12 numbers are a re-run against today's store. The untuned model moved from 5.68% to 5.60%,
most likely from the broken-day check (3 training days dropped) and the lag gap interpolation (`3340046`); the two
were not separated. The target stays at 5.12%: it was fixed before, and moving it now would be fitting the bar to the
result.

## 3. Six 8-week folds inside TRAIN (feature studies)

The untuned model, each fold trained on the rows before it (`notebooks/training/feature_study.ipynb`). The city order
alone moves the full model between 6.76% and 6.79%, so gaps under 0.03 points are noise.

| Variant | MAPE | MAE |
|---|---|---|
| **Load + calendar + weather (the model)** | **6.75%** | **466 MW** |
| Load + calendar | 7.73% | 541 MW |
| Load | 7.78% | 535 MW |
| Load + weather | 7.93% | 551 MW |
| Seasonal-naive baseline | 8.25% | 559 MW |
| Calendar + weather | 9.14% | 648 MW |
| Weather | 10.26% | 725 MW |
| Calendar | 10.30% | 737 MW |
| Holidays: no feature | 6.81% | 469 MW |
| Holidays: flag | 6.82% | 471 MW |
| Holidays: national holidays as Sundays | 6.81% | 471 MW |
| Weather: population weights instead of equal | 6.84% | 474 MW |
| Early stopping, up to 2,000 trees | 7.24% | 507 MW |

On national holiday hours alone: share 11.49%, flag 12.08%, no feature 12.45%, as Sundays 10.38%, baseline 12.08%
(8 holidays, weak evidence).

## 4. Tuning (Optuna, six 8-week folds before VALIDATION)

The tuning folds are not the feature-study folds, so their baseline differs (8.74% against 8.25%). Each run picks the
trial with the best mean fold MAPE and scores only that one on VALIDATION. MAE was not logged.

| Run | Date | Trials (completed + pruned) | Best fold MAPE | Baseline fold MAPE | VALIDATION |
|---|---|---|---|---|---|
| `4e1077bd` | 19.11 | 26 + 74 | 6.92% | 8.74% | 5.43% |
| `7f0b526f` | 03.12 | 6 + 4 | 6.93% | 8.74% | 5.45% |
| **`d249a496` (committed)** | 03.12 | 27 + 73 | **6.89%** | 8.74% | 5.45% |
| `9d8d8ea3` | 03.12 | 9 + 11 | 6.93% | 8.74% | 5.43% |

`d249a496` was committed although two runs score 5.43% on VALIDATION: the choice is by fold MAPE, never by VALIDATION,
or VALIDATION becomes a tuning set. Two folds of the one winter show how far a winter score moves: 10.96% from about
19.11.2024 (Christmas included) and 4.69% from about 14.01.2025, with the baseline at 13.50% and 6.71%.

## 5. One model per season (same folds as section 3)

| Season | One model | One model per season | Baseline |
|---|---|---|---|
| Winter | 5.72% · 462 MW | 5.58% · 449 MW | 7.82% |
| Transition | 5.66% · 363 MW | 6.33% · 407 MW | 7.58% |
| Summer | 6.73% · 423 MW | 7.26% · 458 MW | 7.48% |

The per-season model wins only winter, by 0.14 points, so there is one model.

## 6. Replay by season (07.2024–09.2025)

Each month scored by a model trained on the rows before it (`notebooks/backtest/replay.ipynb`). The untuned model.

| Season | Hours | Model | Baseline |
|---|---|---|---|
| Winter (11.2024–02.2025) | 2,880 | 8.78% · 614 MW | 10.12% · 714 MW |
| Transition | 4,202 | 5.66% · 363 MW | 7.58% · 491 MW |
| Summer | 3,552 | 7.61% · 464 MW | 7.96% · 486 MW |

Single replayed periods (MAPE, model against baseline):

| Period | Model | Baseline |
|---|---|---|
| 27.10.2024 (autumn clock change, 25 h) | 9.56% | 21.22% |
| 30.03.2025 (spring clock change, 23 h) | 3.52% | 3.80% |
| A July 2025 week | 5.85% | 5.49% (model loses, the trigger fires) |
| A January 2025 week | 5.82% | 7.29% |

## 7. Champion/challenger holdouts (live, last 8 weeks)

The challenger trains up to 8 weeks before the run; both are scored on those 8 weeks. Until 03.12 the holdout held
the broken source data (since 03.11) unfiltered, so these numbers measure the data more than the models.

| Run | Champion | Challenger | Holdout hours | Decision |
|---|---|---|---|---|
| 19.11 | none | 18.29% | 1,325 | Promoted (first champion) |
| 20.11 | 19.24% | 19.08% | 1,306 | Promoted |
| 23.11 | 19.57% | 19.63% | 1,263 | Kept |
| 26.11 | 20.35% | 20.52% | 1,261 | Kept |
| 30.11 | 21.26% | 21.33% | 1,244 | Kept |
| 03.12 (after the bounds backfill) | 13.31% | 13.03% | 1,256 | Promoted |

Runs after 03.12 are not in the export. MAE is not logged.

## 8. Live monitoring

The 7-day MAPE of the stored forecasts, as the monitor logged it (broken source data included):

| Day | Model | Baseline | Model loses |
|---|---|---|---|
| 19.11 | 92.97% | 86.27% | yes |
| 20.11 | 110.55% | 103.88% | yes (the trigger fired) |
| 27.11 | 20.02% | 23.22% | – |
| 28.11 | 19.45% | 25.23% | – |
| 29.11 | 15.85% | 30.31% | – |
| 30.11 | 17.26% | 30.73% | – |
| 01.12 | 15.11% | 26.28% | – |
| 02.12 | 14.75% | 22.89% | – |
| 03.12 | 12.71% | 23.16% | – |

Re-scored on 14.12 with the broken-day check, 04.–13.12 (163 hours on 8 accepted days):

| Role | MAPE | MAE |
|---|---|---|
| Champion | 11.75% | 964 MW |
| Challenger | 11.75% | 964 MW (the same version as the champion every day) |
| Seasonal-naive baseline | 17.28% | 1,397 MW |

These forecasts were made from lags inside the broken weeks, so they show the source problem as well as the model.

## Read with care

- **Only section 1 measures the target.** Every other number is from VALIDATION, from inside TRAIN, or from live data
  with a broken source.
- **Winter rests on one winter.** Sections 4 and 6 show how far one winter score moves.
- **Live and holdout scores include broken data** until the day check (14.12); they are not model quality.
- **The untuned VALIDATION score has moved** (5.68% to 5.60%) since the target was derived from it.
