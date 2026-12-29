# Winterload

WinterLoad forecasts the hourly electricity load of Switzerland for the next day, every morning before 08:00.

- **Live:** https://winterload.darker.dev (no login)
- **Video:** TODO video link

![FTI pipelines](docs/media/diagrams/fti_overview.svg)

> [!Note]
> The MLflow experiments are publicly available from 07.12.2026 on [mlflow.darker.dev](https://mlflow.darker.dev)

Production runs on [atc.darker.dev](https://atc.darker.dev) (Kestra) and logs to [ml.darker.dev](https://ml.darker.dev) (MLflow). Writing data is restricted and public data is available on [mlflow.darker.dev](https://mlflow.darker.dev). The same flows and image also run locally with docker compose, see below.

For the proposal see `docs/proposal.pdf`. `docs/architecture.md` explains how the system works: diagrams of the
components, the data model, the data handling, every experiment step by step, and charts of the MLflow runs.

# Run it yourself

## What you need

- git, make, [Docker](https://docs.docker.com/desktop/) with compose, and [uv](https://docs.astral.sh/uv/).
- A free ENTSO-E API key: register at [transparency.entsoe.eu](https://transparency.entsoe.eu/), then create a Web API
  Security Token at https://transparency.entsoe.eu/myAccount/webApiAccess.
- LightGBM needs the OpenMP runtime: `brew install libomp` on macOS, `libgomp1` on Debian/Ubuntu.

Without the key the local services still start and the weather backfills still run. You can't load the electricity
load, so you can't train or forecast. The live site and [mlflow.darker.dev](https://mlflow.darker.dev) need nothing.

## Set up

```shell
git clone https://github.com/D4rkMindz/hslu-winterload.git
cd hslu-winterload
cp .env.example .env
cp .env.docker.example .env.docker
```

Edit `.env` before you go on. `.env.docker` needs no change.

| Key in `.env` | Value |
|---|---|
| `ENTSOE_API_KEY` | your ENTSO-E token |
| `S3_SECRET_ACCESS_KEY` | a secret of your choice for the local object storage, replace the placeholder |
| `KESTRA_POSTGRES_PASSWORD` | a password of your choice |
| `KESTRA_UI_PASSWORD` | 8 or more characters with an uppercase letter and a number |

Keep the other values. `OFFLINE_STORAGE=s3` stores everything on your machine, so you need no Google Cloud account.

```shell
make setup
```

This starts the containers, creates the storage and registers the features. The first run takes a while.

## Open the local services

- Kestra: http://localhost:8080, log in with `KESTRA_UI_USER` and `KESTRA_UI_PASSWORD` from `.env`.
- MLflow: http://localhost:5001
- Stored files: http://localhost:8889

The web UI of the live site does not read this local setup. `make ui-dev` needs data in BigQuery and a service account
key, see [UI](#ui). Use https://winterload.darker.dev to look at it.

## Load data, train, forecast

```shell
YESTERDAY=$(uv run python -c "import datetime as dt; print(dt.date.today() - dt.timedelta(days=1))")
TOMORROW=$(uv run python -c "import datetime as dt; print(dt.date.today() + dt.timedelta(days=1))")
uv run winterload -p features.forecast.backfill -s 2022-01-01 -e $TOMORROW
uv run winterload -p features.energy.backfill -s 2022-01-01 -e $YESTERDAY
uv run winterload -p features.weather.backfill -s 2022-01-01 -e $YESTERDAY
uv run winterload -p training
uv run winterload -p inference --model champion --model baseline
```

- The backfills fetch several years day by day, so they take a long time. They skip days they already hold: run a
  command again if it stops.
- A backfill ends with exit code 1 if it rejects a day, for example because the source has missing hours. The other
  days are stored, so go on with the next command.
- The first `training` run has no champion yet, so its model becomes the champion.
- `inference` forecasts tomorrow. A missing load lag takes the load of an earlier week. It skips hours whose inputs
  are still missing and then ends with exit code 1.

The same steps run on a schedule in Kestra. Its tasks use the local `winterload` image, so run `make build` after you
change the code. Details are in [Infrastructure](#infrastructure), [Orchestrator](#orchestrator) and
[Pipeline](#pipeline).

# How it works

The project follows the feature, training and inference (FTI) pattern: three pipelines that only meet in the stores.
The feature pipeline fills the feature store, the training pipeline puts models into the MLflow registry, and the
inference pipeline reads both and appends its forecasts. Each runs on its own Kestra schedule, so a failed run of one
doesn't stop the others. Monitoring compares the forecasts with the actual load and starts a retrain when the model
falls behind the baseline or the inputs drift. The diagram at the top shows how they connect, and
`docs/architecture.md` explains every step in detail.

## Feature pipeline

The `features` task of `daily_forecast` runs at 07:00 and fetches the last 7 days from ENTSO-E and Open-Meteo again.
Every backfill checks a day and replaces it as a whole, so running one twice is safe. The weather forecast backfill
keeps the days it already holds. The load and the weather measurements are forced (`-f`), so hours that arrive late or
get revised replace the stored ones. A re-fetch that would leave a day with fewer valid hours keeps the stored day.
ENTSO-E can replace the load long after publishing it ([docs/load_sources.md](docs/load_sources.md)), so
`weekly_training` first re-fetches the load of 60 to 8 days ago (task `refetch_load`).

![Feature pipeline](docs/media/diagrams/fti_feature.svg)

## Training pipeline

`weekly_training` compares a challenger with the champion every Monday at 06:00, and monitoring starts the same
comparison when the 7-day MAPE is worse than the seasonal-naive baseline or at least half the inputs drift. The
challenger has to be 3% better than the champion on the same last 8 weeks to be promoted. If the newest load or the
refit fails the data gate, nothing is registered and the serving model stays. Tuning and the final test run by hand:
tuned settings reach the live model only through a committed `tuned.py`.

![Training pipeline](docs/media/diagrams/fti_training.svg)

## Inference pipeline

The `inference` task of `daily_forecast` runs right after the features and forecasts the 24 hours of tomorrow with the
champion, the challenger and the baseline, before the 08:00 issue time. A missing load lag takes the load of one to
four weeks earlier and logs a warning. A model that fails or an hour with missing inputs doesn't stop the rest: the
other rows are stored, the run exits with an error, the flow mails an alert (if SMTP is set), and a rerun adds what is
missing.

![Inference pipeline](docs/media/diagrams/fti_inference.svg)

# Infrastructure

![System design](docs/media/system_design.svg)

First, copy the two example files and adjust the values according to the comments inside:

```shell
cp .env.example .env
cp .env.docker.example .env.docker
```

`.env` holds the settings for `uv run` on your machine, `.env.docker` overrides the ones that differ inside the
containers (Docker service names instead of `localhost`).

## Local
The infrastructure is managed using [docker compose](https://docs.docker.com/desktop/). Spin it up using [make](https://www.gnu.org/software/make/):

```shell
make setup
```

after the first setup, you can start using the docker containers from now on with this command.

```shell
make up
```

Without make, the same steps are:

```shell
docker compose --env-file .env --env-file .env.docker up -d --wait      # make up (and the first step of make setup)
docker compose --env-file .env --env-file .env.docker build winterload  # make build
uv run python -c "from winterload.storage import setup; setup()"        # make setup: create the tables
uv run --env-file .env feast --chdir src/winterload/feature_repo/ apply # make apply: register the feature views
```

With `OFFLINE_STORAGE=bigquery`, `make setup` also runs Terraform first, see [Terraform](#terraform).

Running all containers might take a while during first setup.

LightGBM needs the OpenMP runtime for `uv run` outside Docker: `brew install libomp` on macOS, `libgomp1` on
Debian/Ubuntu. The image already contains it.

Stopping all containers without removing the data can be done using

```shell
make down
# or
docker compose down
```

If you want to clear everything, you can run

```shell
make stop
```

### Object Storage
This project uses [SeaweedFS](https://s3fs.readthedocs.io/en/latest/api.html) for object storage.

The following backends are made available:

- [S3 API](http://localhost:8333/)
- [Filer UI](http://localhost:8889/)
- [Master UI](http://localhost:9333)
- [Admin UI](http://localhost:23646)

Use it in your script like:

```python
from s3fs import S3FileSystem
# Autoconfigured using FSSPEC_S3_ENDPOINT_URL, FSSPEC_S3_KEY, FSSPEC_S3_SECRET
fs = S3FileSystem()
```

## Cloud

### BigQuery
This project uses [BigQuery](https://cloud.google.com/solutions/data-analytics-and-ai) as cloud storage. To set it up 
properly, you need to install the [gcloud CLI](https://cloud.google.com/sdk/docs/install). The Google project needs to have billing and APIs enabled, and must 
be able to create service accounts and provision roles so the terraform setup can be run properly.

To setup the gcloud CLI for this project, please use the commands below.

```shell
gcloud auth application-default login
gcloud auth application-default set-quota-project <your-project-id>
```

After setting up the basics, the service account needs to be provided by the following command. The output of the 
service account will be written to `/secrets` (ignored folder) which then will be automatically mounted by docker compose 
into the `/app/secrets` folder (configured using `GOOGLE_APPLICATION_CREDENTIALS=/app/secrets/gcp-service-account.json` 
in `.env.docker`).

```shell
gcloud iam service-accounts keys create secrets/gcp-service-account.json \
  --iam-account="$(terraform -chdir=infra output -raw service_account_email)"
```

### Terraform

[Terraform](https://developer.hashicorp.com/terraform/install) is used to automatically setup the cloud infrastructure 
for this project. To run it, the Google account has to be allowed to enable APIs, create service accounts and grant roles.

Terraform automatically loads configuration from the .env file.
`GCP_PROJECT_ID`, `BIGQUERY_LOCATION` and `BIGQUERY_DATASET` need to be set accordingly.

The three commands setting up the cloud infrastructure are:

```shell
make tf-init
make tf-plan
make tf-apply
```

The setup script will also automatically setup the cloud infrastructure using `tf-init` and `tf-apply`. 

## Feature Storage

This project uses [Feast](https://feast.dev/) as feature store. It provides online and offline capabilities. For now, 
offline capabilities suffice.

The feature store definition can be found in `src/winterload/feature_repo` which will be mounted to 
`/app/src/winterload/feature_repo` using docker (configured using `FEAST_FS_YAML_FILE_PATH` in .env.docker).

### Offline

The features can be stored either in a local S3 object storage using SeaweedFS or a remove Google Cloud BigQuery database.
The target of the data pipeline can be configured using the `OFFLINE_STORAGE` .env variable and it can be set to either 
`s3` or `bigquery`.

To use BigQuery as a database, you also have Google Cloud setup (see infrastructure) and you have to configure 
`GCP_PROJECT_ID`, `BIGQUERY_LOCATION` and `BIGQUERY_DATASET` accordingly.

## Experiment tracking and model registry

This project uses [MLflow](https://mlflow.org/) for experiment tracking and as model registry. The docker compose
service `mlflow` runs the server, and its UI is at [localhost:5001](http://localhost:5001). Start it with:

```shell
docker compose --env-file .env --env-file .env.docker up -d --wait mlflow
```

The training pipeline needs this server, so start it before `uv run winterload`. `MLFLOW_TRACKING_URI` selects the
server (default: `http://localhost:5001`). Runs, models and aliases live in the Docker volume `mlflow_data`, and
`make stop` deletes that volume. If the server can't be reached, a stage stops with one `TrackingUnavailable` error line and
exit code 1.

The record of the project is [ml.darker.dev](https://ml.darker.dev): every scheduled run on atc.darker.dev logs there. Local
runs log to the compose service by default. To log a local run to ml.darker.dev instead, set in `.env` (and the URI in
`.env.docker` too, for a local Kestra):

```shell
MLFLOW_TRACKING_URI=https://ml.darker.dev
MLFLOW_TRACKING_USERNAME=<your MLflow username>
MLFLOW_TRACKING_PASSWORD=<personal access token from the MLflow UI>
```

Each stage logs to its own experiment, and every run carries the commit of its code (tag `git_sha`). Outside an image it
comes from git, with `-dirty` when tracked files changed. A model whose code version is unknown (`local`) is not
registered:

| Experiment | Runs |
|---|---|
| `winterload/training` | `champion_challenger`, `final_test` |
| `winterload/tuning` | `tuning`, with one nested run per Optuna trial |
| `winterload/monitoring` | `retrain_monitor`, `drift_report` (Evidently HTML report and JSON as artifacts) |
| `winterload/studies` | the comparisons of `notebooks/training/feature_study.ipynb` |

The registered model `winterload-load-forecast` has two aliases. `champion` is the winner refit on all data, for
inference. `champion_eval` stops at the cutoff of the run that promoted it, so later runs can compare against it on
hours it has not seen. Its tag `training_end` records that cutoff.

### Notebooks on note.darker.dev

The notebooks also run on [note.darker.dev](https://note.darker.dev), where `MLFLOW_TRACKING_URI` already points at
ml.darker.dev (signed in as the service account `note`) and S3 is configured to use the servers S3 storage. The features live in BigQuery, so put the
GCP service account key (`secrets/gcp-service-account.json`) into your note home and a `.env` next to the clone with
`OFFLINE_STORAGE=bigquery`, `GOOGLE_APPLICATION_CREDENTIALS=<path to the key>`, `FEAST_FS_YAML_FILE_PATH=<absolute path to
src/winterload/feature_repo/feature_store.bigquery.yaml>` and `RESULTS_PATH=s3://winterload/results`. Leave
`MLFLOW_TRACKING_URI` and the S3 settings out of that `.env`: note sets them.

## Orchestrator

[Kestra](https://kestra.io/) runs the pipeline on a schedule. Production is [atc.darker.dev](https://atc.darker.dev), which
pulls the flows from `main` and the image `ghcr.io/d4rkmindz/hslu-winterload`. Locally, `make up` starts Kestra 2.0 (the same
major version as atc), and its UI is at [localhost:8080](http://localhost:8080). Log in with `KESTRA_UI_USER` and
`KESTRA_UI_PASSWORD` from `.env`.

The flows live in `docker/kestra/files/flows`. Kestra loads them on start and picks up changes to the files, and flows saved in
the UI land in the same folder:

| Flow | Schedule (Zurich time) | Runs |
|---|---|---|
| `daily_forecast` | Daily 07:00 | The three feature backfills over the last 7 days, then `-p inference` for tomorrow with champion, challenger and baseline |
| `daily_monitoring` | Daily 08:00 | `-p monitoring`: retrain triggers (MAPE and drift), publication delays |
| `weekly_training` | Mondays 06:00 | Re-fetch of the load of 60 to 8 days ago, then `-p training`: champion/challenger |
| `tuning` | Manual only | `-p training.tuning --trials <trials>` |
| `final_test` | Manual only | `-p training.final_test`, once |

All training runs through these flows; `uv run winterload -p ...` runs the same code locally, for development.

`daily_forecast` fetches the weather forecasts up to tomorrow, the day the 08:00 forecast is for. It re-fetches the load and the
weather measurements up to yesterday with `-f`, because ENTSO-E revises the load and ERA5 lags by days. After downtime, run it
by hand with a larger `lookback_days`. A forced re-fetch logs days that changed by more than 1%.

Each task starts a container from the local `winterload` image, so run `make build` after changing the code. These containers
get no `.env` file. `docker/kestra/docker-compose.yaml` passes the settings to Kestra as `ENV_*` variables, from `.env` and
`.env.docker`, and the flows read them as `{{ envs.<name> }}`: `ENV_S3_ENDPOINT` becomes `{{ envs.s3_endpoint }}`. A new
setting needs an `ENV_*` line there and an `env:` entry in each flow task.

A final day (2+ days old) with missing rows or a load hour outside 2,000 to 15,000 MW fails the feature task (exit 1, alert mail). A recent partial day only warns.

### Local runs stay out of production

Run `make tf-apply` once, then `make dev-data`. Put these two lines into `.env.docker` (it overrides `.env` for docker
compose) and run `make up`:

```
BIGQUERY_DATASET=winterload_dev
MLFLOW_TRACKING_URI=http://mlflow:5000
```

Local Kestra then writes features, forecasts and models into the copy and the local MLflow, never into `winterload` or
ml.darker.dev.

### Alert mail

`daily_forecast` mails `ALERT_MAIL_TO` when a task fails or inference skipped hours, so you know to run it again once
the data is published. `weekly_training`, `daily_monitoring`, and the manual `tuning` and `final_test` mail when they
fail. `daily_monitoring` also ends in `WARNING` instead of green, and mails, when a check could not run (too few
scored hours for the 7-day MAPE, too short a drift reference, or a source the publication probe could not reach) or
when the image is behind `main`. `weekly_training` ends in `WARNING` and mails when the data gate blocks a model. The
mail is optional: with `SMTP_HOST` empty in `.env` the flows send none and run the same. Set `SMTP_HOST`, `SMTP_PORT`
(SMTPS, default 465), `SMTP_USERNAME`, `SMTP_PASSWORD`, `ALERT_MAIL_FROM` and `ALERT_MAIL_TO` in `.env`, then `make
up`.

`make secrets` fills the four `SMTP_*` values from the 1Password item `srv67/smtp`. 1Password is only where the
maintainer keeps them, nothing else depends on it: without 1Password, write the values into `.env` yourself.

# Pipeline

Run the pipeline using

```shell
uv run winterload
```

Kestra runs it on a schedule, see [Orchestrator](#orchestrator). `-p` picks one stage. The monitoring stage stays out of the
default run, because it runs on its own daily schedule:

```shell
uv run winterload -p monitoring
```

Every run logs the commit of its image. `image_check` asks GitHub for the oldest commit on `main` that the image lacks,
and ends in `WARNING` if that commit is older than a day. `retrain_monitor` scores the model and the seasonal-naive
baseline on the last 7 days, and measures the drift of the same days with Evidently (`drift_report`). It runs
champion/challenger when the model's MAPE exceeds the baseline's, or when at least half of the monitored columns (target,
load lags, weather) drifted. A column drifts when its week lies one standard deviation away from the reference, a limit
set on healthy weeks (`notebooks/monitoring/drift_calibration.ipynb`). Until the final test the reference is the same season
(3 weeks before to 3 weeks after) of every year `champion_eval` trained on, afterwards of the year before: until then, last
year lies in the closed test year. `publication_probe` appends how late the load and weather sources publish to the
result store.

The same retraining in plain words:

![Retraining in plain words](docs/media/diagrams/retraining_simple.svg)

## Training

| Stage | What it does |
|---|---|
| `-p training` | champion/challenger: the challenger trains up to 8 weeks ago, both models score those 8 weeks, the winner refits on all data. The challenger must be 3% better, relative to the champion. The seasonal-naive baseline is scored on the same holdout (`baseline_mape`). The data gate registers nothing if a final day of the last 7 days misses more than 3 load hours (a rejected day counts as missing) or the refit scores worse on the holdout than the winner: the run is tagged `data_gate=blocked`. Each run stores the rows of the serving model (`training_data/serving_train.parquet`) with their SHA-256. Skips if another comparison finished in the last 20 hours; a blocked run does not count. |
| `-p training.tuning --trials 100` | Optuna (TPE, seed 42, median pruning) over the LightGBM settings. Each trial scores six chronological 8-week folds. Before the final test: the folds lie in TRAIN, the run first scores the default model on VALIDATION (the 10% target) and then the best trial once (the gate). Afterwards: the newest folds before the champion/challenger holdout, no gate. |
| `-p training.final_test` | The one read of the test year: checks the committed tuning run in MLflow, fits on TRAIN and VALIDATION, scores the year against the baseline (target MAPE <= 5.12%). Run on 29.12.2026: MAPE 5.58%, target missed, baseline 7.12% ([results](docs/model_results.md)). |

Tuned settings take effect through a commit, not at runtime: each tuning run logs an artifact `tuned_settings.py`. Paste it
into `src/winterload/forecast/model/tuned.py` and commit it. Until then champion/challenger trains with LightGBM's defaults.
`TUNING_RUN_ID` stays next to the settings, champion/challenger logs it as `settings_source`, and `final_test` refuses to
open the year unless that run exists, scored the gate and holds exactly the committed settings; whether it met the gate
is logged and tagged on the `final_test` run (`--tuning-run-id` checks a
different run).

## Inference

```shell
uv run winterload -p inference --target-day 2026-11-27 --model champion --model challenger --model baseline
```

`--target-day` defaults to tomorrow in Zurich, `--model` to `champion`. The stage forecasts every hour of that local day
(23, 24 or 25) with each model: `champion` and `challenger` are aliases in the model registry, `baseline` is the load one
week earlier. At 07:00 the 48h load lag of the evening hours is often not published yet. A missing load lag takes the
load of one to four weeks earlier and logs a warning; training has no such fallback. An hour gets skipped only if those
readings or the weather are missing too. A model that fails to load doesn't stop the others. Either one ends the stage
with exit code 1, and the forecasts it could make are stored. Run it again later to fill the gaps.

Runs only append, to two tables in the offline storage (BigQuery: dataset `winterload`):

| Table | Columns |
|---|---|
| `winterload_forecasts` | `id`, `prediction_time` (the forecast hour, UTC), `model_id` (`winterload-load-forecast/<version>` or `seasonal_naive_168h`), `model_role`, `result` (MW), `run_id` |
| `winterload_forecast_runs` | `id`, `started_at`, `completed_at`, `target_day` |

The view `winterload_forecasts_latest` keeps the newest run's result per `model_role`, `model_id` and hour. The upcoming forecasts:

```sql
SELECT * FROM `winterload.winterload.winterload_forecasts_latest`
WHERE prediction_time >= CURRENT_TIMESTAMP()
ORDER BY model_id, prediction_time
```

When a value was first predicted:

```sql
SELECT f.model_id, f.prediction_time, f.result, MIN(r.started_at) AS first_predicted_at
FROM `winterload.winterload.winterload_forecasts` f
JOIN `winterload.winterload.winterload_forecast_runs` r ON f.run_id = r.id
GROUP BY f.model_id, f.prediction_time, f.result
```

The tables and the view come from `storage.setup()` (`make setup`, or once after an update:
`uv run python -c "from winterload.storage import setup; setup()"`). `winterload_forecast_runs` also records
`run_type` (`scheduled` = started by Kestra's Schedule trigger, `manual` = anything else, including a manual Kestra
run and every CLI run) and `kestra_execution_id`. `make setup` adds both columns to existing tables. On S3 each run writes one Parquet
file per table, and there is no view.

## UI

A public site with the story, the Overview of load and forecasts, a Forecast page with what-if scenarios on the
champion, the Model health and the Runs: a Nuxt 4 app (`web/`) in front of a FastAPI app (`src/winterload/api/`), see
[architecture.md](docs/architecture.md#the-public-ui). Both only read: BigQuery through the repositories with the
service account `winterload-ui` (`bigquery.dataViewer`, `jobUser`), MLflow through the public `https://mlflow.darker.dev`.

```shell
make ui-key     # key of winterload-ui from Terraform to secrets/winterload-ui.json and as 1Password document winterload-ui-gcp (vault srv67)
make ui-dev     # API and site on http://localhost:3000, production BigQuery
make ui-lint    # eslint and vitest in node:24-alpine
make ui-build   # the api and web images
make ui-down
```

Variables of the web container: `NUXT_API_BASE` (the API, `http://api:8000` in `docker-compose.ui.yaml`) and
`NUXT_PUBLIC_GTAG_ID` (GA4 measurement ID; unset, nothing is tracked; it loads only after consent).

The API (same paths under Nuxt; times in Europe/Zurich, load in MW, MAPE as a fraction):

| Endpoint | Returns |
|---|---|
| `GET /api/overview/series` | actual load and forecasts of a date range |
| `GET /api/overview/kpis` | KPI cards of the range |
| `GET /api/overview/weather` | weather of the range |
| `GET /api/overview/heatmap` | error by weekday and hour |
| `GET /api/forecast` | forecast of one day, with the what-if scenario |
| `GET /api/model` | the champion |
| `GET /api/drift` | monitoring and drift |
| `GET /api/runs` | the MLflow runs |
| `GET /api/story` | the numbers of the landing page |
| `GET /healthz` | health check (FastAPI only) |

The API fills its caches at start and every 30 minutes. An expired read up to 6 hours old is served while it
refreshes.

Bad parameters give 422, a source that is down gives 503 `{"error": ..., "source": ...}`. The site never shows the test
year: the Overview starts on 2026-09-23 (at most 92 days), forecast days on 2026-09-24, both derived from
`forecast/evaluation/splits.py`.

## Tests and CI

```shell
make test   # uv run pytest
make lint   # uv run ruff check .
```

`.github/workflows/ci.yml` runs both on every pull request and push to `main`, plus lint, tests and build of `web/` and a build of all images. `publish-image.yml` publishes the image for
atc only after CI passed on `main`. When CI fails on `main`, it opens a GitHub issue.

The image idles (`sleep infinity`) so that `docker compose up` starts no pipeline. To run one stage in it, pass the CLI as
the command, the same way the Kestra flows do:

```shell
docker compose --env-file .env --env-file .env.docker run --rm winterload winterload -p monitoring
```

`winterload -h` lists the stages (`-p`) and their options.

# Data access and results

Only `src/winterload/repository/` reads stored data, and `tests/test_architecture.py` fails if anything else does. Notebooks read
the feature store through repositories and never call an external API.

`weather_measurements` holds two models in its `model` column: `ecmwf_ifs` from the Historical Forecast API and `era5`, the
reanalysis that scores forecasts. Feast only sees `ecmwf_ifs`. ERA5 exists for the days the notebooks score. Add days with a
forced backfill, because the backfill otherwise skips days it already holds:

```shell
uv run winterload -p features.weather.backfill -s 2025-01-31 -e 2025-02-14 -f
```

Notebooks and monitoring keep generated results as CSV objects on SeaweedFS under `RESULTS_PATH` (default
`s3://winterload/results`), and never in git. Start the store with `make up` before `make lab` or `-p monitoring`, and browse it in
the [Filer UI](http://localhost:8889/). The notebooks keep their executed outputs in git, so readers without the store can see the
numbers. `make stop` deletes the SeaweedFS volume with these results, and the publication delays can't be measured again.

## Store layout

```mermaid
flowchart LR
    entsoe([ENTSO-E]) -->|"features.energy.backfill<br/>daily, -f"| load[("energy_load<br/>UTC hour")]
    meteo([Open-Meteo]) -->|"features.forecast.backfill<br/>daily"| wf[("weather_forecast<br/>UTC hour x city")]
    meteo -->|"features.weather.backfill<br/>daily, -f"| wm[("weather_measurements<br/>UTC hour x city x model")]
    load --> lr["LoadRepository.hourly"]
    wf --> wr["WeatherRepository.forecast"]
    lr --> frame["training_frame:<br/>load_dataframe, load_inference_frame"]
    wr --> frame
    frame --> training["training, tuning,<br/>monitoring (drift)"]
    frame --> inference["inference"]
    inference -->|append| fc[("winterload_forecasts<br/>UTC hour x model role x run")]
    inference -->|append| fr[("winterload_forecast_runs<br/>one inference run")]
    fc --> view[["winterload_forecasts_latest<br/>(view, BigQuery only)"]]
    fr --> view
    fc --> fcr["ForecastRepository.scheduled"]
    lr --> monitor["monitoring (MAPE)"]
    fcr --> monitor
    wm -.-> notebooks["notebooks<br/>(ERA5 scores)"]
```

The feature tables hold one day per partition, and a backfill replaces a whole day in one step, so re-fetching a day
is always safe. The forecast tables only append: a new run adds rows and never changes an earlier one.

| Table | One row per | Partition (BigQuery) | File (S3) | Read through |
|---|---|---|---|---|
| `energy_load` | UTC hour (load in MW, 2,000 to 15,000) | `backfill_day` | `energy_load/<day>.parquet` | `LoadRepository.hourly` |
| `weather_forecast` | UTC hour and city (`ecmwf_ifs`, 18 UTC run of D-2) | `backfill_day` | `weather_forecast/<day>.parquet` | `WeatherRepository.forecast` |
| `weather_measurements` | UTC hour, city and model (`ecmwf_ifs`, `era5`) | `backfill_day` | `weather_measurements/<day>.parquet` | notebooks only |
| `winterload_forecasts` | forecast hour, model role and run | day of `prediction_time` | `winterload_forecasts/<uuid>.parquet` | `ForecastRepository` |
| `winterload_forecast_runs` | inference run | day of `started_at` | `winterload_forecast_runs/<uuid>.parquet` | `ForecastRepository` |

Read a range through the repositories, never straight from BigQuery or S3 (`tests/test_architecture.py` enforces
it). Ranges are `[start, end)` in UTC days:

```python
import datetime as dt

from winterload.repository.load import LoadRepository
from winterload.repository.weather import WeatherRepository
from winterload.storage import get_storage

storage = get_storage()  # BigQuery or S3, from OFFLINE_STORAGE
load = LoadRepository(storage).hourly(dt.date(2026, 11, 1), dt.date(2026, 12, 1))  # one value per UTC hour, NaN in gaps
weather = WeatherRepository(storage).forecast(dt.date(2026, 11, 1), dt.date(2026, 12, 1))
```

`docs/runs/outputs.csv` counts the stored rows per table and day since the schedule started.

# Forecast inputs

## Weather forecasts

Each target day D uses one ECMWF IFS run, chosen so that it was published before the forecast is issued at 08:00 Zurich time
on D-1. Open-Meteo published the 00 UTC run at 06:51 UTC on 2026-10-31, which misses 08:00 in summer (06:00 UTC), so the store
holds the 18 UTC run of D-2. The rule lives in `weather_run` in `src/winterload/forecast/features/dataset.py`, and
`notebooks/benchmark/weather_run_choice.ipynb` scores both runs against ERA5: the safer run costs 0.14 C of temperature error in
February and gains 0.06 C in July.

The Single Runs archive sets the limits of the history:

- It starts on 2024-03-14, so weather starts on 2024-03-16, and data from before that can't train the model.
- It adds the 18 UTC cycle on 2024-08-06. Earlier days use the 12 UTC run of D-2.
- It has no 18 UTC run for the target days 2025-08-06 and 2025-08-09, and single variables are empty on 2025-08-07,
  2025-08-08, 2025-08-10, 2025-08-11 and 2026-06-24. Hours in those gaps drop out of the training frame.

The four cities combine with an unweighted mean. Population weights scored worse on six chronological folds
(`notebooks/training/feature_study.ipynb`).

## Holidays

The `holidays` package lists public holidays per canton, and only New Year, Ascension, 1 August and Christmas hold in all 26.
The model trains on `holiday_share_ch`, the share of Swiss residents whose canton has a public holiday on the local date.
`is_holiday_ch` marks the dates where that share reaches 50%: those four days plus Good Friday, Easter Monday, Whit Monday and
26 December. See `src/winterload/forecast/features/holidays_ch.py`, and `notebooks/training/feature_study.ipynb` for the errors on
holiday hours.

## Model settings

`PreliminaryModel` keeps LightGBM's defaults, written out in `src/winterload/forecast/model/preliminary.py`, because the tuning
target measures against it:

| Setting | Value | Controls |
|---|---|---|
| `n_estimators` | 100 | Number of trees |
| `learning_rate` | 0.1 | Weight of each tree |
| `num_leaves` | 31 | Tree complexity |
| `max_depth` | -1 (no limit) | Tree complexity |
| `min_child_samples` | 20 | Tree complexity: rows per leaf |
| Early stopping | Off | Scored worse on the folds (`notebooks/training/feature_study.ipynb`) |

`notebooks/training/feature_study.ipynb` compares feature groups, weather weights, settings and seasonal models on six 8-week
chronological folds before the test year, and logs each comparison to MLflow.

| Feature set | Mean MAPE | Mean MAE (MW) |
|---|---|---|
| Load + calendar + weather | 6.75% | 466 |
| Load + calendar | 7.73% | 541 |
| Load | 7.78% | 535 |
| Load + weather | 7.93% | 551 |
| Seasonal-naive baseline | 8.25% | 559 |
| Calendar + weather | 9.14% | 648 |
| Weather | 10.26% | 725 |
| Calendar | 10.30% | 737 |

Shuffling the order of the cities within an hour gives 6.76% to 6.79% for the first row, so a smaller gap says nothing.
`WeatherRepository` sorts the cities, which keeps results reproducible.

# Originality check

Lists checked on 2026-10-31. The table names the closest projects, and none of them forecasts a country's hourly grid load.

| List | Closest projects | What they predict |
|---|---|---|
| [mlops-lab.ch FS26](https://mlops-lab.ch/semesters/fs26.html), 15 projects | gizstrom | Daily PV output of one private rooftop installation |
| [mlops-lab.ch HS26](https://mlops-lab.ch/semesters/hs26.html), 19 projects in progress | Negative Hours; Swiss Control Area Balance Forecast | German-Luxembourg hours with negative prices; Swiss system imbalance at 15-minute resolution |
| [KTH ID2223 2022/23](https://id2223kth.github.io/assignments/project/ServerlessMLProjectsID22232023.html) | Predict Electricity Demand in NYC; Electricity Price Prediction for Sweden | [Daily demand in New York](https://github.com/aykhazanchi/id2223-scalable-ml/tree/master/proj), trained on observed NOAA weather; SE3 prices |
| [KTH ID2223 2024](https://id2223kth.github.io/assignments/2024/ID2223Projects2024.html) | None on energy | |
| [KTH ID2223 2025](https://id2223kth.github.io/assignments/2025/ID2223Projects2025.html) | Cross Border Energy Flow Predictor; three on Swedish prices | Flows and prices |
| [KTH ID2223 2026](https://id2223kth.github.io/assignments/2026/ID2223Projects2026.html) | Green Energy Prediction; SE3 Electricity Price Prediction | [Hourly wind and solar generation in Sweden](https://github.com/cimun/id2223_project), whose README does not say which weather trains it; SE3 prices |

Two things set this project apart:

- **Winter drift.** It runs from October to January, into the heating season, so monitoring and retraining meet real drift.
  The retrain trigger compares against the baseline, so a seasonal rise in error that also hits the baseline does not fire it.
- **Archived forecasts.** It trains on forecast runs that were published before each 08:00 issue time, the input it sees in
  production.

# LICENSE
proprietary (for now)