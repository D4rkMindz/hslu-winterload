# Defence questions: what the lecturers may ask

Hard questions on WinterLoad, grouped by topic. Each has a short answer with the numbers to quote and, where there is
one, the weak spot to admit before someone else finds it. The slides in `docs/media/slides/` go with them; the
table at the end maps questions to slides.

Sources: `docs/proposal.pdf` (v2), `docs/ms3_summary.tex`, `data/review-01-feedback.md`, the code as of 28.12.2026.
Every model and score in one place: [model_results.md](model_results.md).

## 1. Problem and success target

### 1.1 Your target is 5.12% MAPE. Where does that number come from, and isn't it arbitrary?

It is 10% below the VALIDATION MAPE of the untuned LightGBM model (5.68%), and 33% below the seasonal-naive baseline on
the held-out year in the proposal (7.6%; 7.12% on the values the final test used, so 28%). Version 1 set 6.5%, which the untuned model already met (reviewer point B1/A4), so the bar
moved to something a tuned model has to earn.

**Weak spot:** the 10% is a choice, not derived from a business need. Say so, and say what a trader would care about
instead: the error in the peak hours and in MW, not a yearly average percentage.

### 1.2 Who uses a national day-ahead load forecast, and would they use yours?

Traders and balance-group managers bid on the same quantity day-ahead. Swissgrid publishes its own forecast, so the
project's value is the system around the model (scheduling, monitoring, retraining), which the proposal states openly.

**Weak spot:** no comparison with Swissgrid's or ENTSO-E's own day-ahead forecast. If asked, offer it as the obvious
next benchmark.

### 1.3 Why MAPE and not MAE or RMSE?

The Swiss load never comes near zero (lowest real hour about 2,800 MW), so MAPE is stable and readable across seasons.
Every run also logs MAE in MW.

**Weak spot:** MAPE weighs a 300 MW miss at night more than the same miss at the evening peak, which is the opposite of
what matters for the grid.

### 1.3b Why did you write MAPE and MAE yourself instead of using a library?

There was no good reason: they were two one-line NumPy functions. Since `52103f6` both come from `sklearn.metrics`
(`mean_absolute_percentage_error`, `mean_absolute_error`), and averages use NumPy and pandas. The formula is the same,
and over 89 live days the values were identical, so no earlier number changes. scikit-learn also raises an error on
missing values, where the old functions returned NaN.

## 2. Leakage and the test year

### 2.1 How do you know the test year is really untouched? *(slide 9)*

Three guards. The split is by time (TRAIN to 01.07.2025, VALIDATION to 23.09.2025, TEST to 23.09.2026). Tuning folds lie
inside TRAIN, and VALIDATION scores only the untuned model and the best trial, once each. `final_test_guard` allows one
read and writes a marker; live training (`training_windows`), monitoring and the drift reference skip the year until
that marker exists, which is since the final test on 29.12.2026. A storage guard in a real-data check raised on any read inside the year, and none occurred.

**Weak spot:** the rows right after the test year read its last week as lag inputs. That is what any live forecast does,
and no metric scores those hours, but be ready to say it.

### 2.2 You missed your target. What does the final test say?

It ran once, on 29.12.2026 (MLflow run `9100cac4`), and the marker refuses a second read. A missed target is a result, not
a failure: tuning until the target is met would turn the test year into a validation set. Say:

> "On the test year the model scored 5.58%, so I missed my target of 5.12%. I set that target before I read the year,
> 10% below the untuned model, after the reviewers called the first one too easy, and I did not move it afterwards.
> On the same hours the seasonal-naive baseline scores 7.12%, so the model is 22% better than the baseline, and better in
> every month. Four tuning runs all ended at 5.43 to 5.45% on VALIDATION, so more tuning would not close the gap; new
> inputs would."

| | Model | Baseline |
|---|---|---|
| Test year (8,736 hours) | 5.58% · 402 MW | 7.12% · 511 MW |
| November to February | 4.71% | 6.67% |
| April to September 2026 | 6.66% | 8.11% |

Every month: `docs/model_results.md`, section 1.

**Weak spot:** the summer half costs the target, and the worst month is May (7.84%). Three things not to say: that the
target is met in winter (it covers the year, and the split was looked at afterwards), that the target was too strict (you
chose it), and that the test year was unusual (you have no evidence for it). If asked which inputs: school holidays, and
for the first hours of D a lag shorter than 48 hours (D 00:00 to about 05:00 could use the 24-hour lag, see slide 10).

**If asked about 8,736 instead of 8,760 hours:** the archive has no complete weather run for 24.06.2026. **If asked about
7.6% for the baseline in the proposal:** that is an earlier number on earlier load data (the proposal names Energy-Charts).

### 2.2b In MS1 you scored a model on the test year (6.15%). Isn't the year already burnt?

Partly, yes. In MS1 the untuned LightGBM scored 6.15% on the test year, with the old weather source (runs that did not
exist at 08:00). That one read happened before the guard existed. Since then nothing was trained, tuned or selected on
the year: the target comes from VALIDATION (5.68%), tuning folds lie inside TRAIN, and the guard's marker was empty until the final test.
What the read leaked is one number for a model and a weather source that are both gone.

**Weak spot:** you knew a ballpark for the year when you set the target. Admit it; the target was derived from
VALIDATION, not from 6.15%.

### 2.3 At 08:00, what does the forecaster actually know? Why a 48-hour lag? *(slide 10)*

The weather comes from the ECMWF 18 UTC run of D-2, published with up to 8 hours of delay, so it exists well before
08:00 on D-1. The load is published 1.6 to 2.5 hours late (ENTSO-E), so the newest value at 08:00 is from early
morning. For the first target hour (D 00:00) a 24-hour lag would be D-1 00:00, which is available. But for the last
hour (D 23:00), the 24-hour lag would be D-1 23:00, which is still in the future. The 48-hour lag is the shortest that
exists for all 24 hours, and a unit test pins it.

### 2.4 You trained on archived weather forecasts. Why not observed weather, which is more accurate?

Observed weather does not exist at 08:00 for the next day. A model trained on it learns from better inputs than it gets
in production, a training-serving skew. The first fix (the 00 UTC run of D-1) was wrong in summer, because that run
was published after 06:00 UTC (08:00 Zurich); the store now holds the 18 UTC run of D-2. Its cost: temperature MAE
1.62 instead of 1.48 °C in February.

## 3. Model and evaluation

### 3.1 Does the model beat the baseline, and in which season? *(slide 11)*

In every season of the replay, each month scored by a model trained on the months before it:

| Season | Model MAPE | Baseline MAPE |
|---|---|---|
| Winter (2,880 h) | 8.78% | 10.12% |
| Transition | 5.66% | 7.58% |
| Summer | 7.61% | 7.96% |

**Weak spot:** winter rests on one winter (2024/25). Two neighbouring tuning folds score 10.96% (from about 19.11.2024,
Christmas included) and 4.69% (from about 14.01.2025), so one winter MAPE is uncertain by several points.

### 3.2 Your tuning missed its own gate. Why commit the tuned settings anyway? *(slide 12)*

Untuned 5.68% on VALIDATION, tuned 5.45%, target 5.12%. The tuned settings are better than the defaults on VALIDATION,
which is what weekly training needs. The gate decides whether the target is in reach, not whether the settings are
used. Tuning again until VALIDATION passes would make VALIDATION a tuning set.

**Weak spot:** 4 tuning runs scored 5.43–5.45%: the model family seems to have plateaued, so more trials will not
close the gap. Features, not tuning, would.

### 3.3 Why one LightGBM for all 24 hours, and why not a statistical model (SARIMAX, Prophet)?

Trees capture the interaction of hour, weekday and temperature without hand-made terms, train in seconds, and need no
stationarity. The hour is a feature, so one model serves all horizons (16 to 39 hours ahead).

**Weak spot:** no SARIMAX or Prophet baseline was run. Seasonal-naive is a strong but simple baseline; a reviewer may
want a model-based one.

### 3.4 Your proposal lists `heating_degree` and `load_mean_7d`. Where are they?

They are not in the model. The features are calendar (hour, weekday, month, weekend, holiday share), load lags 48, 72
and 168 hours, and the mean of 4 cities' temperature, cloud cover and radiation. A tree splits temperature itself, so a
heating-degree term adds nothing a tree can't do, and the feature study measured the groups that are in.

**Weak spot:** proposal v2 (03.12) still names them. Fix the text or be ready to say it is out of date.

### 3.5 On the website, a cold snap of −8 °C raises the load less than −4 °C. Why?

For 29.12.2026 (3.8 to 8.2 °C) the page shows +1,966 MWh for −8 °C, and −4 °C gives +5,924 MWh. The shift by −8 °C takes the
day to about −4 °C, and only 145 of the 12,841 training hours before the test year are colder than −2 °C. A tree model
can't extrapolate: below its last split on temperature the forecast stays flat or follows a few unusual hours. The
scenario shows what the model learned, not what physics says.

**Weak spot:** a real cold spell is the case where the forecast matters most, and there the model has the least data.

## 4. Champion/challenger and retraining

### 4.1 On 03.12 the challenger won 13.03% against 13.31%. Is that a real difference?

Probably not: 0.28 points on one 8-week holdout is noise-sized. Solved since: the challenger must now be 3% better,
relative to the champion (`MIN_IMPROVEMENT` in `src/winterload/forecast/lifecycle/promotion.py`), so this result would
keep the champion.

**Weak spot:** that holdout was full of broken source days (see 5.1), so both numbers measure the data more than the
models. The margin is a choice, and there is still no significance test (Diebold-Mariano).

### 4.1b Live, the champion and the challenger give the same forecast. What does the challenger do?

The stored forecasts since 05.12 name the same registry version for both roles every day (v10 until 07.12, v12 from
08.12, v14 on 14.12), so the live champion/challenger comparison compares a model with itself. The real decision runs
in weekly training on the 8-week holdout, not on the live rows. Why the `challenger` alias follows the champion was not
checked; look at the registry aliases before the defence.

### 4.2 When does the system retrain, and why those thresholds?

Weekly on Monday, plus a trigger: the 7-day MAPE above the baseline's (ratio 1.0), or at least half of the monitored
columns drifted. The ratio 1.0 replaced 0.9, which fired on the summer average of the replay; 1.0 fires only when the
model loses to the baseline, as in the replayed July week (5.85% against 5.49%). Champion/challenger only promotes a
model that is 3% better, so a needless retrain costs compute, not quality.

### 4.3 Your drift share went from 75% to 92% in a day. What is drifting? *(slide 13)*

Mostly the comparison, not the data. The reference was the whole training frame (every season), and the monitored
window is one December week, so load, lags, temperature and radiation drift by construction, and more so as winter
deepens. Calendar columns drifted from how the window was cut. Now the reference is the same season (3 weeks before to 3
weeks after) of every year the champion trained on, only the 7 measured columns are monitored, and a column drifts at one
standard deviation. On 129 healthy weeks before the test year this raises 4 alarms, and it catches a load that is 30% low
in all 129 (`notebooks/monitoring/drift_calibration.ipynb`). The window of 19.11. has 0% instead of 83%.

**Weak spot:** the stored weather forecasts start in March 2024, so the winter reference is one winter (2024/25). A load
that is only 15% off is mostly missed; the 7-day MAPE against the baseline has to catch that.

### 4.4 What happens if a scheduled run fails?

A rejected or incomplete final day ends the task with exit code 1 and an alert mail. There is no catch-up by design: the
next day re-fetches the last 7 days, and `weekly_training` re-fetches 60 to 8 days ago. Inference writes the forecast rows first and the run row last, so a failed run
leaves no half run, and a rerun adds what is missing.

Solved since MS3: a monitoring run that skips its check ends in `WARNING` and mails
(`docker/kestra/files/flows/main_winterload_daily_monitoring.yml`).

## 5. Data quality

### 5.1 Your live MAPE was 110%, then 13%. Is the model broken? *(slides 1–4)*

The source is. On 16–17.11 the load stuck at 24,781 MW, then at 672 MW; the 2,000–15,000 MW bound fixed that. From
03.11 whole days run 30% low or up to 80% high inside the bounds. On 14.12.2026 Energy-Charts showed the same values.
By 28.12.2026 both sources showed plausible values for October and November, see [load_sources.md](load_sources.md).
The new check drops 14 of 82 live days, 3 of 631 training days and none in the test year as stored.
Stuck runs and spikes now reject a day too. On the stored load since 2022 they reject three more days (30.09.2023,
06.07.2024, 17.11.2026), none in the test year.

**Weak spot:** for six weeks the champion/challenger decisions, the retrain triggers and the drift ran on broken
labels. Say which decisions that touched (the 03.12 promotion).

### 5.1b ENTSO-E changed 2026 afterwards. Which values is your test year measured on? *(final test)*

On the values stored on 26. and 29.10.2026, before the test was run. ENTSO-E's values from January to September 2026 are
different today, by 7.9% on average over the test year. The store keeps the version the target was set for, and a re-fetch
must not touch the test year. The newer version isn't clearly better: it has 17 MW on 01.07.2026.

**Weak spot:** the two label versions are further apart than the 5.12% target, so the final MAPE carries that uncertainty.

### 5.2 How would you notice the next source failure?

Partly solved. Before a model is registered, the data gate (`src/winterload/forecast/lifecycle/data_gate.py`) checks
the last 7 days. If a final day misses more than 3 hours, the serving model stays and the run mails. A forced re-fetch
logs days that changed by more than 1%.

**Weak spot:** the gate runs only with a comparison, and monitoring has no metric for rejected days.

### 5.3 The proposal names Energy-Charts as the label source. Why ENTSO-E?

ENTSO-E publishes 1.6 to 2.5 hours after the hour, Energy-Charts 4.0 to 5.9 hours (publication probe, 8 observations
each). Both now show plausible values for November, but they differ by 9 to 11% in October and November 2026, so
ENTSO-E stays the label (see [load_sources.md](load_sources.md)).

**Weak spot:** proposal v2 still says Energy-Charts with ENTSO-E as fallback.

## 6. MLOps and operations

### 6.1 What does Feast give you that a BigQuery table doesn't?

Less than the slides suggest. Feast registers the feature views over the BigQuery tables (`feast apply`), but training
and inference read the tables directly through the repositories in `src/winterload/repository`, without Feast's
point-in-time join (`Storage.read_range`). Point-in-time correctness comes from the code instead: the 48-hour minimum
lag and the weather run chosen per issue time, both in `dataset.py` and both pinned by tests. The repositories are the
only code that reads stored data, and a test enforces that.

**Weak spot:** Feast is close to decorative, and the online store is unused. Say it plainly: one batch forecast per day
needs neither, and a single read path tested for leakage was the simpler way to the same guarantee.

### 6.2 Can you reproduce the model that served on a given day?

Every training run logs the commit of its code, the settings' tuning run, and its training frame as an MLflow dataset.
Every comparison also stores the rows of the serving model with their SHA-256, and a model without a known commit is not
registered (`src/winterload/repository/champion.py`).
The registry keeps every version; aliases (`@champion`, `@challenger`, `@champion_eval`) point at them. A rollback is a
`git revert` of `tuned.py` or moving an alias.

### 6.3 Why self-host Kestra and MLflow instead of a managed cloud service?

The lecturers confirmed that self-hosting counts if the result is accessible. The data lives in BigQuery (managed); the
orchestration and tracking run on the author's server (srv67), which keeps the cost at zero.

**Weak spot:** one server is a single point of failure, with no backup policy described.

### 6.4 What did the system cost to run, and what would it cost to scale?

BigQuery reads are small (thousands of rows per run); LightGBM trains in seconds once limited to 4 threads (403 s with
16 threads, 4.4 s with 4, on 2,000 trees). Scaling to more bidding zones means one model per zone and parallel tasks in
Kestra, not a bigger machine.

## Questions and slides

| Slide | File | Questions |
|---|---|---|
| 1–4 | `1_live_load_breaks.png` to `4_rejected_days.png` | 5.1, 5.2 |
| 5–8 | `5_system_architecture.png` to `8_inference_pipeline.png` | 4.2, 4.4, 6.1–6.3 |
| 9 | `9_time_splits.png` | 2.1, 2.2, 2.2b |
| 10 | `10_issue_time.png` | 2.3, 2.4 |
| 11 | `11_model_vs_baseline.png` | 3.1 |
| 12 | `12_tuning_gate.png` | 1.1, 3.2 |
| 13 | `13_drift_reference.png` | 4.3 |
| 14 | `14_all_scores.png` | 1.1, 2.2, 3.1, 3.2 |
