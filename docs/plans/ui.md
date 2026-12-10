# Plan: public winterload UI (winterload.darker.dev)

Executed phase by phase by separate low-effort Sonnet agents. Read `.claude/architecture-guide.md` section 8 first:
refactors/fixes, then features, then tests by a separate agent that never edits `src/` or `web/app`.

## 1. Goal and decisions

A public, read-only, login-free site that tells the winterload story with live numbers and lets visitors inspect the
forecasts, run what-if scenarios on the champion model and see its health. A Nuxt 4 BFF (`web/`) talks to a FastAPI app
(`src/winterload/api/`) that reads BigQuery through the existing repositories and MLflow through the public
`https://mlflow.darker.dev` without credentials. Both run as images on srv67 behind the edge nginx.

| Topic | Decision |
|---|---|
| Access | Public, no login, https://winterload.darker.dev, read-only everywhere |
| Data | BigQuery only through `repository/` (`OFFLINE_STORAGE=bigquery`), in-process TTL cache 10 min |
| MLflow | Only the public https://mlflow.darker.dev, no credentials; champion = registry alias `champion` |
| Pages | Landing (story), Overview, Forecast, Model, Runs |
| Test-year guard | Forecast days start 2026-09-24 (first Zurich day after the test year); Overview range starts 2026-09-23, max 92 days |
| In-sample | Serving version's `training_end` tag, fallback version creation date; label only |
| Web stack | Nuxt 4 SSR/Nitro, Tailwind 4, own `ui/` components + cva, @nuxt/icon, @nuxtjs/i18n, vue-echarts, vitest, npm, Node 22 alpine, Docker only |
| BFF | `server/api/*.ts` proxy to `NUXT_API_BASE`; browser talks to Nuxt only; same paths as FastAPI |
| API | `uvicorn winterload.api:app`, pydantic params, TTL cache, `/healthz`, 503 `{"error": ...}` when a source is down |
| Images | `api` target in root Dockerfile and `web/Dockerfile`, pushed as `ghcr.io/d4rkmindz/hslu-winterload-api` / `-web` |
| GCP | SA `winterload-ui`: `bigquery.jobUser` (project), `bigquery.dataViewer` (dataset); key by Terraform, `make ui-key` to 1Password |
| Privacy | GA4 via nuxt-gtag only after consent, ID from `NUXT_PUBLIC_GTAG_ID`, none = no tracking |
| i18n / theme / a11y | en/de (browser language, cookie, header switch); class-based dark mode; Inter + JetBrains Mono self-hosted; WCAG 2.2 AA; colour-blind-safe palette |
| Process | One Sonnet/low agent per phase; agents `git add` only, never commit/push; srv67 work on branch `winterload-ui` |

Out of scope for agents: `terraform apply`, `make tf-apply`, `make setup`, BigQuery writes, ansible, ssh, deploys.

Global stop rule for every phase: on any failure stop and report; never rerun a failing command more than once; no
background commands; no pipes into head/tail. Agents never run `git add` or `git commit` (several phases run in
parallel on one index): the phases' `git add` steps below mean "list these paths in your report"; the main session
stages them after review, and the user commits.

## 2. API contract

Conventions (all endpoints):
- FastAPI path = BFF path under Nuxt (`/api/...`). `/healthz` exists on FastAPI only.
- Times are ISO 8601 strings with offset in Europe/Zurich (`2026-12-10T08:00:00+01:00`). Dates are `YYYY-MM-DD`
  (Zurich local day). Query dates are Zurich local days. "Today" = `now` in Zurich (injected clock, see below).
- Load and forecasts are in MW. MAPE is a fraction (0.0615 = 6.15 %), as in `forecast/metrics.py`.
- Errors: `422` pydantic body `{"detail": [...]}` for bad params (and for the business guards below); `503`
  `{"error": "<short text>", "source": "bigquery" | "mlflow"}` when that source fails. Errors are never cached.
- Cache: in-process TTL 600 s keyed by the endpoint name plus validated arguments (`api/cache.py`, `TTLCache`
  with an injected clock). Champion: `ChampionRepository.serving_info()` is asked at most once per 60 s; the model is
  reloaded only when the alias's version number changed. What-if requests reuse the cached input frame and only run
  `predict`; predictions are not cached.
- Nuxt BFF handlers do not cache (plain `defineEventHandler`): FastAPI's bounded TTL cache is the only cache, and a
  BFF cache keyed by visitor-chosen what-if values would let anyone fill the Nitro memory. The edge limits `/api/` to
  30 req/min/IP. A page loads at most 6 endpoints; no polling faster than 60 s.
- `NEW` marks a repository method or `forecast/` function that does not exist yet (built in P3).

Business guards (shared, in `forecast/dashboard.py`, pure):
- Derived from `forecast/evaluation/splits.py` (`TEST_END = 2026-09-23`, exclusive, in UTC days), never literals:
  `FIRST_OVERVIEW_DAY = TEST_END` (2026-09-23); `FIRST_FORECAST_DAY = TEST_END + timedelta(days=1)` (2026-09-24: the
  Zurich day 2026-09-23 starts at 22:00 UTC on 2026-09-22, inside the test year); `MAX_RANGE_DAYS = 92`.
- Overview `start >= FIRST_OVERVIEW_DAY`, `end <= tomorrow`, `start <= end`, `(end - start).days + 1 <= 92`.
- Forecast `FIRST_FORECAST_DAY <= day <= tomorrow`. Violations: 422.

### 2.1 `GET /api/overview/series`
Params: `start: date` (default today-6), `end: date` (inclusive, default tomorrow). Guards above.
Response:
```
{ "start": date, "end": date,
  "models": [{"role": "champion"|"challenger"|"baseline", "model_id": str|null}],
  "points": [{"time": iso, "actual": float|null, "champion": float|null, "challenger": float|null,
              "baseline": float|null}] }      # one per UTC hour of the local days, ascending
```
Sources: `LoadRepository.hourly(start, end)` (actual); `ForecastRepository.scheduled(start, end, role)` per role;
`models[].model_id` from `ForecastRepository.rows(...)` NEW (newest row per role). Dates padded by one day on both
sides for the UTC/local mismatch, then sliced with `local_day_bounds`. Tomorrow's points have `actual: null`.

### 2.2 `GET /api/overview/kpis`
Params: none (7 days ending yesterday, Zurich).
```
{ "window": {"start": date, "end": date},
  "mape_7d": {"champion": float|null, "challenger": float|null, "baseline": float|null, "hours": int},
  "freshness": {
    "newest_load_hour": iso|null,
    "champion_model_id": str|null,
    "last_run": {"id": str, "started_at": iso, "completed_at": iso, "target_day": date,
                 "run_type": "scheduled"|"manual", "rows_written": int,
                 "skipped_hours": [iso]}|null } }
```
Sources: `forecast.dashboard.mape_by_model(actual, forecasts)` NEW (hours where actual and the model's forecast
exist; a model with none gives null); `newest_load_hour` = last non-NaN of `LoadRepository.hourly`; `last_run` and
`skipped_hours` from `ForecastRepository.runs(start, end)` NEW (skipped = expected hours of `target_day` minus
distinct `prediction_time` rows of the run, via `forecast.dashboard.skipped_hours` NEW); `champion_model_id` from
`ForecastRepository.rows` NEW.

### 2.3 `GET /api/overview/weather`
Params: `day: date` (default tomorrow; `FIRST_OVERVIEW_DAY..tomorrow`).
```
{ "day": date, "points": [{"time": iso, "temperature_2m": float|null, "cloud_cover": float|null,
                           "shortwave_radiation": float|null}] }
```
Source: `training_frame.load_inference_frame(storage, day)` (existing; shares the cache entry `inputs:<day>` with 2.5).
`WEATHER_COLUMNS` from `forecast/features/dataset.py`.

### 2.4 `GET /api/overview/heatmap`
Params: `start`, `end` as in 2.1 (default last 7 days ending yesterday); `role: champion|challenger|baseline`
(default champion).
```
{ "role": str, "cells": [{"weekday": 0-6 (Mon=0), "hour": 0-23, "mape": float|null, "n": int}] }  # 168 cells
```
Source: `forecast.dashboard.error_heatmap(actual, forecast)` NEW (Zurich local hour and weekday).

### 2.5 `GET /api/forecast`
Params: `day: date` (default tomorrow; guard `FIRST_FORECAST_DAY..tomorrow`), `temp_offset: float` (-10..10, step
0.5, default 0), `cloud_scale: float` (0..200 percent, default 100), `radiation_scale: float` (0..200, default 100),
`holiday: stored|none|full` (default stored), `contributions: bool` (default true). Offsets not a multiple of 0.5: 422.
```
{ "day": date, "model_id": str,                       # winterload-load-forecast/<version>
  "in_sample": bool, "training_end": date|null, "training_end_source": "tag"|"created_at"|null,
  "what_if": {"temp_offset": float, "cloud_scale": float, "radiation_scale": float, "holiday": str},
  "expected_value": float|null,                       # LightGBM pred_contrib last column, MW
  "hours": [{
     "time": iso, "skipped": bool,
     "missing": [str],                                # input columns that are NaN (after what-if)
     "actual": float|null, "champion": float|null, "baseline": float|null,
     "inputs": {"temperature_2m": float|null, "cloud_cover": float|null, "shortwave_radiation": float|null,
                "holiday_share_ch": float|null, "hour": int, "day_of_week": int, "month": int, "is_weekend": int,
                "load_lag_48h": float|null, "load_lag_72h": float|null, "load_lag_168h": float|null},
     "contributions": {"<feature>": float}|null }] }  # null when skipped or contributions=false
```
Sources: input frame `load_inference_frame` (existing, cached `inputs:<day>`); actual `LoadRepository.hourly`;
champion `ChampionRepository.load_model("champion")` (existing, returns model and model_id; cached by version);
`forecast.dashboard.apply_what_if(frame, temp_offset, cloud_scale, radiation_scale, holiday)` NEW (temperature
added, cloud scaled and clipped to 100, radiation scaled, `holiday_share_ch` stored|0|1; lags and calendar
untouched); `forecast.dashboard.contributions(model, frame)` NEW (`model.estimator.predict(X, pred_contrib=True)`,
last column = expected value); baseline = `seasonal_naive_forecast` (existing); `skipped` = any model input NaN
(`split_complete` existing); `ChampionRepository.serving_info()` NEW for `in_sample`/`training_end`;
`forecast.dashboard.is_in_sample(day, training_end)` NEW (`day < training_end`, `training_end` exclusive).
The what-if only changes `champion`; `baseline` and `actual` stay as stored.

### 2.6 `GET /api/model`
No params.
```
{ "registered_model": "winterload-load-forecast", "alias": "champion", "version": str, "created_at": iso,
  "model_id": str,
  "tags": {"holdout_mape": float|null, "promoted_at": iso|null, "training_end": date|null,
           "training_end_source": "tag"|"created_at"|null},
  "links": {"model": url, "mlflow": "https://mlflow.darker.dev"} }
```
Source: `ChampionRepository.serving_info()` NEW. `holdout_mape`/`promoted_at` are tags of the serving version when
present; otherwise of the `champion_eval` version (`load_champion()` existing logic, but without loading the model).

### 2.7 `GET /api/drift`
Params: `days: int` (1..365, default 90).
```
{ "latest": {"run_id": str, "started_at": iso, "drift_share": float, "threshold_share": float,
             "drifted_columns": int, "retrain": bool, "reference_kind": str,
             "columns": [{"name": str, "score": float, "drifted": bool, "method": str|null}],
             "run_url": url, "report_url": url|null}|null,
  "history": [{"run_id": str, "started_at": iso, "drift_share": float|null, "threshold_share": float|null,
               "model_mape_7d": float|null, "baseline_mape_7d": float|null, "run_url": url}] }
```
Source: `ChampionRepository.runs_table([MONITORING_EXPERIMENT], since)` (existing; columns `metrics.drift_share`,
`metrics.score.<col>`, `metrics.drifted.<col>`, `params.method.<col>`, `metrics.model_mape_7d`, ...). The drift run is
the run with `metrics.score.*` columns (name `RUN_NAME` in `pipeline/monitoring/drift_report.py`); the monitor run
holds `model_mape_7d`/`baseline_mape_7d`. Pure shaping in `forecast.dashboard.drift_latest(table)` and
`drift_history(table)` NEW. `run_url` = `https://mlflow.darker.dev/#/experiments/<experiment_id>/runs/<run_id>`;
`report_url` = `.../#/experiments/<eid>/runs/<rid>/artifacts` (the Evidently `drift_report.html` artifact).

### 2.8 `GET /api/runs`
Params: `start`, `end` (default last 30 days ending today; max 92 days; no lower bound beyond `FIRST_OVERVIEW_DAY`),
`run_type: all|scheduled|manual` (default all).
```
{ "runs": [{"id": str, "started_at": iso, "completed_at": iso, "target_day": date, "run_type": str,
            "kestra_execution_id": str|null,
            "rows_written": {"champion": int, "challenger": int, "baseline": int},
            "skipped_hours": int}] }     # newest first
```
Source: `ForecastRepository.runs(start, end)` NEW (runs table joined with per-run, per-role row counts;
`skipped_hours` = expected hours of `target_day` minus the largest role count, 0 if no rows).

### 2.9 `GET /api/story`
No params. One call for the landing page; each part may be null on its own failure.
```
{ "load": {"newest_hour": iso, "newest_mw": float}|null,
  "model": {"model_id": str, "holdout_mape": float|null, "promoted_at": iso|null}|null,
  "mape_7d": {"champion": float|null, "baseline": float|null}|null,
  "drift": {"drift_share": float, "threshold_share": float, "started_at": iso}|null,
  "forecast_runs_30d": int|null,
  "unavailable": ["bigquery"|"mlflow"] }
```
Composed in `api/routes/story.py` from the same cached values as 2.2, 2.6, 2.7, 2.8. Always 200 unless all parts
fail (then 503 `{"error", "source"}`).

### 2.10 `GET /healthz` (FastAPI only)
`{"status": "ok"}`; no external calls.

## 3. Phases

Dependencies: P1, P3, P6 own disjoint files and run in parallel. P2 needs user actions U1 and U2. P4 needs P3.
P5 needs P4. P7 and P8 need P6 (P7 against the contract in section 2; they own disjoint files) and run in parallel.
P9 needs P7 and P8. P10 needs P3, P4 and P6. P11 needs U4 (images published).

All phases: agent `sonnet`, effort `low`. Use Context7 (`resolve-library-id`, `query-docs`) for library syntax
(Nuxt, @nuxtjs/i18n, nuxt-gtag, vue-echarts, FastAPI, Tailwind 4), as the user's rules require.

### P1 srv67 changes (branch `winterload-ui`)
Repo `/Users/bjorn/code/infrastructure/srv67`. Owns: `stacks/mlflow/public.conf.template`,
`roles/edge/templates/site.conf.j2`, `roles/edge/templates/00-http.conf.j2`, `services.yml` (header comment only),
the edge role's route parsing (find where `login_paths` is read: `grep -rn login_paths roles/ filter_plugins/ 2>/dev/null`),
`renovate.json`, `README.md`. Dependencies: none.
1. `git switch -c winterload-ui` (the only git command allowed besides `status`/`add`).
2. (a) `public.conf.template`: replace the allow-list map with a deny list. `$mlflow_public_read` = 1 for every
   `GET|HEAD`, plus `POST` on `(ajax-)?api/2.0/?mlflow/(experiments|runs|logged-models|model-versions|registered-models)/search`,
   `experiments/search-datasets`, `api/3.0/mlflow/traces/(search|batchGetInfos)`, `POST /graphql`; then override to 0 for
   anything under `users`, `permissions`, `tokens`, `webhooks`, `scorers`, `gateway`, `ajax-api/2.0/mlflow/users`, and the
   plugin's admin routes (`/oidc/`, `/api/2.0/mlflow/(users|permissions)`), for GET too. Writes (PUT/PATCH/DELETE and
   non-search POST) stay 0. Update the header comment: the public user's grants alone decide what is visible.
   Keep it a `map` (two maps are fine: `$mlflow_public_denied` first, then read); do not touch the server block.
3. (b) `services.yml` header: document `api_paths: [/api/]  # optional: prefixes with their own rate limit (30 req/min per IP, burst 20, all methods)`.
   `00-http.conf.j2`: add `limit_req_zone $srv67_limit_key zone=srv67_api:10m rate=30r/m;`. `site.conf.j2`: after the
   `login_paths` loop emit, per `route.api_paths`, `location ^~ {{ path }} { limit_req zone=srv67_api burst=20 nodelay; limit_req zone=srv67_general burst=200 nodelay; <location_body> }`
   (both zones, as the login block does). Wire `api_paths` through the route parsing exactly like `login_paths` (default `[]`).
4. (c) `renovate.json`: add a package rule `matchPackageNames: ["/^ghcr\\.io/d4rkmindz/hslu-winterload-/"]`,
   `schedule: ["at any time"]`, `automerge: false`, `pinDigests: true`. Keep JSON valid.
5. (d) `README.md`: section "Public MLflow grants": in the ml.darker.dev admin UI, group `mlflow-public` gets
   `READ` on experiments `^winterload.*$` and `READ` on registered models `^winterload.*$`; nothing else; grants live in the
   `mlflow_auth` database.
6. Run the repo's checks: see its `Makefile`/`README` (`make help`); at least `python3 -m json.tool renovate.json`
   and, if present, `make lint` / `make test` / `ansible-playbook --syntax-check` (syntax check only, never apply).
   Render the template test if the repo has one (`ls tests/`).
7. `git add` the files above. Report the diff summary.

### P2 live verification (after U1 and U2)
Owns: nothing (read-only checks; writes no files). Run from `/Users/bjorn/code/ai/26H.MLOPS-winterload`, each once:
1. `MLFLOW_TRACKING_URI=https://mlflow.darker.dev uv run python -c "import mlflow; m=mlflow.lightgbm.load_model('models:/winterload-load-forecast@champion'); print(type(m))"` (no credentials in the env: `env -u MLFLOW_TRACKING_USERNAME -u MLFLOW_TRACKING_PASSWORD`).
2. Anonymous registry lookups with `MlflowClient`: `get_model_version_by_alias(name, "champion")`, `get_model_version`, `search_model_versions`, `search_experiments`.
3. Download one artifact of a `winterload/monitoring` run (`mlflow.artifacts.download_artifacts(run_id=..., artifact_path="drift_report.json")`).
4. `curl -s -o /dev/null -w "%{http_code}\n" https://mlflow.darker.dev/ajax-api/2.0/mlflow-artifacts/artifacts/<non-winterload experiment id>/<run>/artifacts/x` must be 403 (pick a run of a non-winterload experiment; ask via report if none exists).
5. Reproduce the earlier 500: `curl -si https://mlflow.darker.dev/api/2.0/mlflow-artifacts/artifacts/5/<run>/artifacts`
   and report the status, body and the likely cause (that path is not a real MLflow artifacts route; the list route is
   `/api/2.0/mlflow-artifacts/artifacts?path=<experiment>/<run>/artifacts`; compare with `docker logs` evidence only if
   given; do not ssh).
Pass: 1-3 succeed, 4 returns 403. Report each result in one line. On a failure stop and report; do not fix anything.

### P3 backend prep (step 1 refactor/fix, step 2 new code)
Owns: `src/winterload/repository/`, `src/winterload/forecast/`, `src/winterload/pipeline/training/champion_challenger.py`,
`pyproject.toml`, `uv.lock`, `infra/`. Must not touch `tests/` (existing tests must keep passing, so every changed
signature gets a defaulted new parameter). Dependencies: none.

Step 1, fix (no new behaviour for existing callers):
1. `repository/champion.py`: `replace_serving_model(self, serving_model: PreliminaryModel, training_end: dt.date | None = None) -> str`
   sets `TRAINING_END_TAG` on the new serving version when `training_end` is given, then the alias. `promote(...)`
   gains `serving_training_end: dt.date | None = None` and passes it on.
2. `pipeline/training/champion_challenger.py`: both call sites pass `holdout_end` (the exclusive end of the serving
   training data: `serving_train = self._training_frame(holdout_end)`): `registry.promote(..., serving_training_end=holdout_end)`
   and `registry.replace_serving_model(serving_model, training_end=holdout_end)`.
3. `uv run pytest` and `uv run ruff check .` must pass.

Step 2, new code (production code only):
4. `repository/champion.py`: add `@dataclass(frozen=True) class ServingInfo` (`version: str`, `model_id: str`,
   `created_at: dt.datetime`, `tags: dict[str, str]`, `training_end: dt.date | None`, `training_end_source: str | None`,
   `holdout_mape: float | None`, `promoted_at: str | None`) and
   `ChampionRepository.serving_info(self) -> ServingInfo`: version of alias `champion` (`SERVING_ALIAS`);
   `training_end` from the tag (`"tag"`) else the version's `creation_timestamp` date (`"created_at"`); `holdout_mape` and
   `promoted_at` from the serving version's tags, else from the `champion_eval` version's tags (`EVALUATION_ALIAS`); raise
   `ModelNotRegistered` / `TrackingUnavailable` as `load_model` does. Do not call `_training_end` (it needs run access).
   Check that an anonymous client may call `get_model_version_by_alias` (P2 confirms).
5. `repository/forecast.py`: add
   `ForecastRepository.rows(self, start: dt.date, end: dt.date) -> pd.DataFrame` (columns `prediction_time` UTC,
   `model_role`, `model_id`, `result`, `run_id`, `started_at`, `run_type`; all runs, via `read_appended` on both tables as
   `scheduled` does, window padded like `scheduled`) and
   `ForecastRepository.runs(self, start: dt.date, end: dt.date) -> pd.DataFrame` (columns `id`, `started_at`,
   `completed_at`, `target_day`, `run_type`, `kestra_execution_id`, `rows_champion`, `rows_challenger`,
   `rows_baseline`; runs with `started_at` in `[start, end)`; counts of distinct `prediction_time` per role).
6. New `forecast/dashboard.py` (pure, no I/O, no imports from `repository/` or `storage/`): constants
   `FIRST_FORECAST_DAY`, `FIRST_OVERVIEW_DAY`, `MAX_RANGE_DAYS`, `TEMP_OFFSET_RANGE = (-10.0, 10.0)`,
   `SCALE_RANGE = (0.0, 200.0)`, plus
   - `validate_overview_range(start: dt.date, end: dt.date, today: dt.date) -> None` and `validate_forecast_day(day: dt.date, today: dt.date) -> None`, raising `InvalidRequest(ValueError)` defined in `winterload/errors.py` style (subclass of `StageError` is not needed; a plain `ValueError` subclass in this module);
   - `apply_what_if(frame: pd.DataFrame, temp_offset: float, cloud_scale: float, radiation_scale: float, holiday: str) -> pd.DataFrame` (returns a copy; `cloud_scale` and `radiation_scale` are percent; cloud clipped to 100; `holiday` in `stored|none|full`);
   - `contributions(model: PreliminaryModel, frame: pd.DataFrame) -> tuple[pd.DataFrame, float]` (per-feature contributions indexed like `frame`, columns `model.feature_columns`, and the expected value; the frame must have no NaN in the feature columns);
   - `is_in_sample(day: dt.date, training_end: dt.date | None) -> bool` (`training_end is not None and day < training_end`);
   - `mape_by_model(actual: pd.Series, forecasts: dict[str, pd.Series]) -> dict[str, tuple[float | None, int]]` (MAPE and hour count over hours where both exist; reuse `forecast.metrics.mape`);
   - `error_heatmap(actual: pd.Series, forecast: pd.Series) -> pd.DataFrame` (columns `weekday`, `hour`, `mape`, `n`; Zurich local time; always 168 rows, `mape` NaN where `n == 0`);
   - `skipped_hours(target_day: dt.date, present: pd.DatetimeIndex) -> list[pd.Timestamp]` (hours of the local day, 23/24/25 via `local_day_bounds`, missing from `present`);
   - `drift_latest(table: pd.DataFrame) -> dict | None` and `drift_history(table: pd.DataFrame) -> list[dict]` shaping the `runs_table` output as in 2.7.
7. `pyproject.toml`: add dependency group `api = ["fastapi>=0.115", "uvicorn[standard]>=0.30"]` under `[dependency-groups]`
   (look up current versions with Context7 or `uv add --group api fastapi "uvicorn[standard]"` which also updates the lock).
   Run `uv lock` if you edited by hand. Also add `httpx` to the `dev` group (TestClient needs it) and `api` to
   `[tool.uv] default-groups` only if the file already uses `default-groups`; otherwise CI and tests use `uv sync --locked --group api`.
8. `infra/main.tf`: `google_service_account.ui` (`account_id = "winterload-ui"`, `display_name = "Winterload UI (read-only)"`,
   `depends_on` like `pipeline`); `google_project_iam_member.ui` with `roles/bigquery.jobUser` on the project;
   `google_bigquery_dataset_iam_member.ui` with `roles/bigquery.dataViewer` on `google_bigquery_dataset.offline_store`;
   `google_service_account_key.ui`. `infra/outputs.tf`: `output "ui_service_account_key"` with
   `value = google_service_account_key.ui.private_key` (base64 JSON), `sensitive = true`. Run
   `terraform -chdir=infra fmt`, `terraform -chdir=infra init -backend=false` (providers only, no state bucket) and
   `terraform -chdir=infra validate` (never plan/apply/`make tf-init`).
9. Commands that must pass: `uv run pytest`, `uv run ruff check .`, `terraform -chdir=infra validate` (after the init above),
   `uv run pytest tests/test_architecture.py`.
10. `git add` the owned paths. Report new names and signatures.

### P4 FastAPI app and Dockerfile api target
Owns: `src/winterload/api/`, `Dockerfile`. Dependencies: P3.
Files under `src/winterload/api/`:
- `__init__.py`: `from winterload.api.app import app` (so `uvicorn winterload.api:app` works).
- `deps.py`: `@dataclass class Services` (`storage: Storage`, `champion: ChampionRepository`-like object with
  `serving_info()`, `load_model(alias)`, `runs_table(experiments, since)`, `now: Callable[[], dt.datetime]`);
  `get_services() -> Services` builds the real one lazily (`get_storage()` from `winterload.storage`,
  `champion_repository()` from `repository/factory.py`, built per request on first use and again after a
  `TrackingUnavailable`, because `ChampionRepository.__init__` pings MLflow). Tests override it with
  `app.dependency_overrides[get_services]`. Never import `settings` at module import time in a way that exits when env
  is missing (architecture guide section 7): read settings inside `get_services`.
- `cache.py`: `class TTLCache(ttl_seconds: float = 600.0, clock: Callable[[], float] = time.monotonic)` with
  `get_or_set(key: tuple, factory: Callable[[], T]) -> T` (thread-safe with a lock; exceptions not cached).
- `schemas.py`: pydantic response models for 2.1-2.9 (field names exactly as in section 2) and `ErrorBody(error: str, source: str)`.
- `params.py`: query-param dependencies (`pydantic` `Annotated[..., Query(...)]`) with the bounds of section 2; the
  business guards call `forecast.dashboard.validate_*` and turn `InvalidRequest` into `HTTPException(422)`.
- `errors.py`: exception handlers: `TrackingUnavailable`, `ModelNotRegistered`, `MlflowException`, `OSError` from MLflow
  -> 503 `{"error", "source": "mlflow"}`; `google.api_core.exceptions.GoogleAPIError` and `winterload.errors.StageError`
  from storage -> 503 `{"source": "bigquery"}`. Messages short, no credentials, no stack traces.
- `routes/overview.py` (2.1-2.4), `routes/forecast.py` (2.5), `routes/model.py` (2.6, 2.7), `routes/runs.py` (2.8),
  `routes/story.py` (2.9), `routes/health.py` (2.10). Routes are thin: validate, call cache, call repositories and
  `forecast/` functions, shape the response. Convert times with `tz_convert("Europe/Zurich").isoformat()`.
- `app.py`: `app = FastAPI(title="winterload", docs_url=None, redoc_url=None, openapi_url=None)`; include routers;
  register handlers. GET only (no POST/PUT anywhere; `allow_methods` not needed, no CORS: the BFF is server-side).
  The champion is cached as `(version, model)`; `serving_info()` is checked at most every 60 s.
Dockerfile: turn the file into stages without changing the existing image's final result: `FROM ... AS base`
(everything up to and including `ENV PATH`), `FROM base AS api` (runs `uv sync --locked --group api` after the
dependency layer, `ARG GIT_SHA`, `chown`, `USER nonroot`, `EXPOSE 8000`, `CMD ["uvicorn", "winterload.api:app", "--host", "0.0.0.0", "--port", "8000"]`,
`HEALTHCHECK` using python `urllib` against `/healthz`) and the last stage `FROM base AS pipeline` holding the current
tail (`ARG GIT_SHA`, chown, `USER nonroot`, `CMD ["sleep", "infinity"]`) as the DEFAULT final stage (it must stay last so
`docker build .` and `docker compose build winterload` are unchanged). Keep the uv cache mounts.
Commands that must pass: `uv run pytest`, `uv run ruff check .`,
`docker build --target api -t winterload-api:test .` and `docker build -t winterload:test .` (both once).
Smoke test (once, no real credentials needed): `docker run --rm -e MLFLOW_TRACKING_URI=http://127.0.0.1:1 winterload-api:test python -c "import winterload.api"`.
`git add src/winterload/api Dockerfile`.

### P5 API and backend tests
Owns: `tests/` only (may not edit `src/`, `web/`). Dependencies: P3, P4. Run `uv sync --locked --group api` first.
Add `tests/api/` (+ `tests/api/conftest.py`) and `tests/forecast/test_dashboard.py`, `tests/repository/test_forecast_runs.py`,
`tests/repository/test_champion_serving_info.py`, extend the champion tests for the `training_end` tag. Fixtures:
fake `Services` (in-memory `Storage` fake or fake repository objects returning small DataFrames, a fake registry with
`serving_info`, `load_model` returning a tiny LightGBM `PreliminaryModel` fitted on 200 synthetic rows, `runs_table`),
an injectable clock. Cases:
- Every endpoint of section 2: 200 shape (field names and types), and 503 `{"error", "source"}` when the fake source
  raises (`bigquery` vs `mlflow`); `/healthz`.
- Validation: missing/invalid dates 422; overview `start` before 2026-09-23 -> 422, `end` after tomorrow -> 422, range of 93
  days -> 422, 92 days -> 200; forecast `day` 2026-09-23 -> 422, 2026-09-24 -> 200, tomorrow+1 -> 422;
  `temp_offset` -10.5, 10.5 and 0.25 -> 422, -10 and 10 -> 200; `cloud_scale` -1 and 201 -> 422; unknown `holiday` -> 422.
- What-if: offset shifts `temperature_2m` by exactly the offset; cloud 200 % clips at 100; radiation 0 gives 0;
  `holiday=none` gives 0 and `full` gives 1 in `holiday_share_ch`; baseline and actual unchanged; skipped hours listed with
  `missing`; contributions sum (plus expected value) equals the prediction within 1e-6; `contributions=false` gives null.
- In-sample: day before `training_end` true, on `training_end` false; tag absent -> `training_end_source == "created_at"`.
- Cache: a second identical call does not hit the fake repository again (counter), advancing the injected clock by 601 s
  does; a what-if change reuses the cached inputs (input fetch counter stays 1); an error is not cached; the model is
  reloaded only when the alias version changes.
- Pure functions: `mape_by_model`, `error_heatmap` (168 rows, weekday/hour in Zurich time incl. a DST-change day),
  `skipped_hours` (23/24/25 hours), `drift_latest`, `drift_history`.
Commands that must pass: `uv run pytest`, `uv run ruff check .`. A failing test goes back as a bug report to P3/P4
(report it, do not fix `src/`); the test stays as written unless the spec in section 2 is wrong.
`git add tests`.

### P6 web scaffold
Owns: `web/` (everything except `web/app/pages/*` content beyond empty stubs, which P7/P8 fill). Dependencies: none.
Mirror `/Users/bjorn/code/nodejs/ha-external-login` (read its `package.json`, `nuxt.config.ts`, `app/assets/css/main.css`,
`Dockerfile`, `eslint.config.mjs`, `vitest.config.ts`) with the same versions: nuxt ^4.2.2, @nuxt/eslint ^1.12.1,
@nuxt/icon ^2.1.1, @nuxtjs/i18n ^10.2.1, tailwindcss + @tailwindcss/vite ^4.1.18, class-variance-authority ^0.7.1,
nuxt-gtag ^4.1.0, vitest ^4.1.10, eslint ^9.39.2, lucide-vue-next, dayjs; plus echarts, vue-echarts,
@fontsource-variable/inter, @fontsource-variable/jetbrains-mono, @iconify-json/lucide. No Node on the host: every npm
command runs as `docker run --rm -v "$PWD/web":/app -w /app node:22-alpine npm ...` (run from the repo root).
Generate `package-lock.json` with `npm install` in that container.
1. `web/package.json` scripts: `dev` (`nuxt dev --host 0.0.0.0`), `build`, `lint` (`eslint .`), `test` (`vitest run`),
   `postinstall` (`nuxt prepare`). `web/nuxt.config.ts`: modules `@nuxt/eslint`, `@nuxtjs/i18n`, `nuxt-gtag`, `@nuxt/icon`;
   `vite.plugins: [tailwindcss()]`; `runtimeConfig: { apiBase: '' }` (private, env `NUXT_API_BASE`, default
   `http://api:8000`); `nitro: { preset: 'node-server' }`; i18n `strategy: 'no_prefix'`, locales en/de, `langDir: 'locales'`,
   `detectBrowserLanguage: { useCookie: true, cookieKey: 'winterload_lang', fallbackLocale: 'en', redirectOn: 'root' }`,
   per-locale `files` lists `['common.json', 'pages.json', 'story.json']` under `i18n/locales/en/` and `.../de/`
   (P6 creates them with the shared keys; P7 owns `pages.json`, P8 owns `story.json`, both start as `{}`);
   gtag `initMode: 'manual'`, `id` empty by default so that `NUXT_PUBLIC_GTAG_ID` fills it at runtime (verify the option
   name against the nuxt-gtag docs via Context7).
2. `web/app/assets/css/main.css`: `@import "tailwindcss"`, `@custom-variant dark (&:where(.dark, .dark *));`, fontsource
   imports (`@import "@fontsource-variable/inter";` and jetbrains-mono), `@theme` tokens: font families Inter / JetBrains
   Mono, semantic colours with WCAG AA contrast in light and dark, and the chart palette as CSS variables (Okabe-Ito:
   `#0072B2` champion, `#E69F00` challenger, `#009E73` baseline, `#D55E00` actual-highlight/error, `#CC79A7`, `#56B4E9`;
   actual load is neutral grey/near-black; each series also gets a distinct line dash or marker so colour is never the only cue).
   Visible focus ring (`outline 2px`, offset 2px), `prefers-reduced-motion` respected.
3. Dark mode: `app/app.vue` head script (inline, `tagPosition: 'head'`) sets `.dark` on `<html>` from `localStorage.theme`
   or `prefers-color-scheme` before paint; `app/components/ui/ThemeToggle.vue` toggles and stores it.
4. `app/components/ui/`: `Button.vue`, `Card.vue`, `Badge.vue`, `Select.vue`, `Tabs.vue`, `Toggle.vue` (switch, `role="switch"`),
   `Slider.vue`, `Skeleton.vue`, `Callout.vue` (info/warning/error, `role="status"`/`alert`), `DataState.vue` (props
   `pending`, `error`, slot for content; renders the message "temporarily unavailable" instead of failing), each with cva
   variants (`variants.ts` per component or inline). No @nuxt/ui.
5. Layout: `app/layouts/default.vue` with skip link, header (logo text, nav to `/`, `/overview`, `/forecast`, `/model`,
   `/runs`, language switch en/de, theme toggle), `<main id="main">`, footer (links to https://mlflow.darker.dev, the repo,
   "Cookie settings" button). Mobile menu is keyboard accessible. Pages: empty stubs `app/pages/{index,overview,forecast,model,runs}.vue`
   with an `<h1>` from i18n (`pages.*.title`).
6. gtag consent: `app/composables/useConsent.ts` (cookie `winterload_consent` = `granted`|`denied`, 12 months;
   `state`, `grant()`, `deny()`, `reset()`), `app/components/ConsentBanner.vue` (shown only if `NUXT_PUBLIC_GTAG_ID` is set and no
   decision exists; non-modal, keyboard reachable, equal-weight Accept/Decline buttons), `app/plugins/gtag-consent.client.ts` (calls
   `useGtag().initialize()` only when consent is `granted` and the ID is set; no ID = no banner, no script, no request).
   Footer "Cookie settings" calls `reset()`.
7. Shared composables (logic lives here so P9 can test it): `app/composables/useQueryState.ts` (reads/writes typed state in
   `route.query`, `router.replace`), `app/composables/useChartExport.ts` (`toCsv(rows, columns): string`, `downloadCsv(filename, rows)`;
   CSV with `;`-free RFC 4180 quoting, UTF-8 BOM), `app/utils/format.ts` (`formatMw`, `formatPercent`, `formatZurichTime(iso, locale)` using dayjs + utc + timezone plugins with `Europe/Zurich`),
   `app/utils/palette.ts` (the series colours and dash styles), `app/components/chart/BaseChart.vue` (vue-echarts client-only wrapper:
   `<ClientOnly>`, `tooltip`, `dataZoom` slider + inside zoom, `toolbox` saveAsImage, legend that toggles series, `aria-label`
   from a prop, a visually hidden `<table>` fallback of the data, theme from the dark class, CSV download button using `useChartExport`).
   Register echarts via `echarts/core` `use([...])` to keep the bundle small (LineChart, BarChart, HeatmapChart, GridComponent, TooltipComponent, DataZoomComponent, LegendComponent, VisualMapComponent, ToolboxComponent, CanvasRenderer).
8. BFF helper `server/utils/api.ts`: `apiGet<T>(event, path, query)` using `$fetch(`${useRuntimeConfig().apiBase}${path}`, { query })`;
   maps a FastAPI 422 to a 422, 503 and network errors to a 503 `{error, source}`; strips everything else (no upstream
   details to the browser). `server/api/healthz.get.ts` returns `{status: 'ok'}` for the compose health check.
   (P7 adds the endpoint handlers.)
9. `web/Dockerfile` (three stages, same shape as ha-external-login's, Node 22 alpine, `ARG NODE_VERSION=22.21`):
   `base` (WORKDIR /app, copy package files), `dev` (`npm install`, `EXPOSE 3000`, `CMD ["npm","run","dev"]`; source mounted
   by compose), `build` (`npm ci`, copy sources, `npm run build`), `production` (copy `.output`, `ENV NODE_ENV=production
   NITRO_PORT=3000 NITRO_HOST=0.0.0.0`, non-root user, `HEALTHCHECK` with `wget -qO- http://127.0.0.1:3000/api/healthz`,
   `CMD ["node", ".output/server/index.mjs"]`). `web/.dockerignore` (`node_modules`, `.nuxt`, `.output`).
10. `web/eslint.config.mjs` as in the reference. `web/vitest.config.ts`: include `tests/**/*.test.ts`, environment `node`,
    aliases `~/`, `~~/`, `#shared/`. `web/tsconfig.json` extending `./.nuxt/tsconfig.json`. `web/.env.example`
    (`NUXT_API_BASE=http://api:8000`, `NUXT_PUBLIC_GTAG_ID=`). `web/.gitignore` (`node_modules`, `.nuxt`, `.output`, `.env`).
11. Commands that must pass (each once): `docker run --rm -v "$PWD/web":/app -w /app node:22-alpine npm install`,
    `... npm run lint`, `... npm run build`, `... npm run test` (vitest exits non-zero with no tests: add
    `passWithNoTests: true`), `docker build --target production -t winterload-web:test web`.
12. `git add web`. Report: file list and anything the P7/P8 agents must know (component names, composable signatures).

### P7 web pages, BFF and charts (Overview, Forecast, Model, Runs)
Owns: `web/app/pages/{overview,forecast,model,runs}.vue`, `web/app/components/{overview,forecast,model,runs}/`,
`web/server/api/**` (except `healthz.get.ts`), `web/app/composables/use{Overview,Forecast,Model,Runs}*.ts`,
`web/i18n/locales/{en,de}/pages.json`. Dependencies: P6. Contract: section 2 (types go to `web/shared/types/api.ts`,
which P7 owns, mirroring every response shape).
1. BFF handlers, one per endpoint of 2.1-2.9, file names `server/api/overview/series.get.ts`, `kpis.get.ts`,
   `weather.get.ts`, `heatmap.get.ts`, `forecast.get.ts`, `model.get.ts`, `drift.get.ts`, `runs.get.ts`, `story.get.ts`; each
   forwards only the whitelisted query params with `apiGet` and is wrapped in `defineCachedEventHandler(..., { maxAge: 60, swr: true, getKey })`
   keyed by the full query string.
2. Every section is its own component with its own `useFetch` and `DataState`, so one failing endpoint shows its message
   and the rest of the page still renders. State of each page lives in the query string via `useQueryState`
   (`?start=&end=&models=champion,baseline&day=&compare=&temp=&cloud=&rad=&holiday=`), so URLs are shareable.
3. Overview (`/overview`): `RangePicker` (two date inputs `min=2026-09-23`, max tomorrow, max 92 days; presets "7 days",
   "30 days", "92 days"; validation message, not an exception), `SeriesChart` (actual + champion/challenger/baseline lines,
   tomorrow shaded as "forecast only", model toggles in the legend, dataZoom, tooltip, CSV), `KpiCards` (7-day MAPE per model
   as numbers + the freshness block: newest load hour, last run time, its skipped hours, champion model_id), `WeatherCard`
   (tomorrow's temperature_2m, cloud_cover, shortwave_radiation as three small charts or sparkline rows with CSV),
   `ErrorHeatmap` (hour x weekday, role select, `visualMap` with a colour-blind-safe sequential scale and the value in the tooltip).
4. Forecast (`/forecast`): `DayPicker` (`min=2026-09-24`, `max` tomorrow; the 2026-09-23 test-year edge explained in a
   `Callout`), `ScenarioControls` (temperature offset slider -10..10 step 0.5, cloud 0-200 %, radiation 0-200 %, holiday
   radio stored/none/full, "Reset"; debounce 300 ms; each control has a label and a numeric input for keyboard users),
   `ForecastChart` (actual, champion, baseline for the day; `in_sample` days carry a visible "in-sample: the model trained on
   this day" `Badge` and a note), `InputsTable` (per-hour inputs, cells for missing inputs and skipped hours marked with
   text and icon, not only colour; CSV), `ContributionsChart` (stacked bars per hour, features coloured with the palette,
   expected value shown as a baseline line or first bar, tooltip lists contributions), `CompareDay` (second `DayPicker`; renders
   two `ForecastChart`s stacked or an overlay with the second day's curve dashed, state `compare=`).
5. Model (`/model`): `ChampionCard` (version, model_id, `holdout_mape`, `promoted_at`, `training_end` with
   `training_end_source`, links to the registered model on mlflow.darker.dev), `DriftCard` (latest share vs threshold as a
   gauge or bar, drifted columns count, per-column score table with drifted flag, links to the run and the Evidently
   report), `MonitoringHistory` (lines: drift_share with threshold, and model vs baseline 7-day MAPE; CSV).
6. Runs (`/runs`): `RunsTable` (columns: started, completed, target day, type badge scheduled/manual, rows written per model,
   skipped hours, Kestra execution ID as plain text in `font-mono`, copy button), filter by type and date range (query
   string), CSV.
7. All texts through i18n keys `pages.<page>.*` in `pages.json` (en and de, both complete); times through `formatZurichTime`;
   no hard-coded strings in components.
8. Commands that must pass (each once, from the repo root): `docker run --rm -v "$PWD/web":/app -w /app node:22-alpine npm run lint`,
   `... npm run build`, `... npm run test`. To try it against the real API when P4 is done: P10's `make ui-dev` (never required here).
9. `git add` the owned paths.

### P8 landing data story
Owns: `web/app/pages/index.vue`, `web/app/components/story/`, `web/app/composables/useStory*.ts`,
`web/i18n/locales/{en,de}/story.json`. Dependencies: P6 (uses `GET /api/story` from section 2; the BFF handler `story.get.ts`
belongs to P7, so P8 calls it through `useFetch('/api/story')` and mocks nothing).
1. Scrollytelling in 6 sections, in this order, each a `<section>` with `aria-labelledby`, a headline, 2-4 sentences, one live
   number or small chart from the API, and a link to the matching page: (1) the question (tomorrow's electricity load of
   Switzerland, forecast at 08:00 the day before; newest actual load from `story.load`; link `/overview`), (2) data sources
   (ENTSO-E/Swissgrid load, Open-Meteo weather in four cities, holidays; show the three weather input names and the newest
   load hour), (3) the pipeline (Kestra orchestrates, Feast stores features, MLflow tracks and registers; a static
   step diagram built from components, with `forecast_runs_30d`; link `/runs`), (4) model and champion/challenger
   (LightGBM, weekly retraining, promotion on an 8-week holdout; `story.model` numbers; link `/model`), (5) live results vs
   baseline (7-day MAPE champion vs seasonal-naive baseline as two bars, with a mini `SeriesChart` reuse from P7 only if it
   exists; otherwise numbers only; link `/forecast`), (6) drift (drift_share vs threshold from `story.drift`; link `/model`).
2. Scroll behaviour: CSS scroll-snap or IntersectionObserver reveal with `prefers-reduced-motion` turned into plain stacked
   sections; no scroll-jacking; keyboard and screen reader order = DOM order; a "skip to results" link.
3. Draft en/de text from `README.md`, `docs/architecture.md`, `docs/proposal.tex` (read them from the repo root; they are
   outside `web/`, read-only). Mark every key of the story that is a draft with a top-level JSON key `"_draft": true`, which
   the user reviews in U7. Plain language, no claims the numbers on the page do not show; every number via the API, none hard-coded.
4. Each section degrades alone: if `story.<part>` is null show "Live numbers are temporarily unavailable." (key `story.unavailable`).
5. Commands that must pass (each once): `docker run --rm -v "$PWD/web":/app -w /app node:22-alpine npm run lint`, `... npm run build`, `... npm run test`.
6. `git add` the owned paths.

### P9 web tests
Owns: `web/tests/` only (no edits to `web/app`, `web/server`, `web/shared`). Dependencies: P7, P8. vitest, environment node.
Cases: `useChartExport` (`toCsv` quoting of commas, quotes and newlines, BOM, header order, empty rows); `format.ts`
(`formatZurichTime` across the 2026-10-25 DST change, `formatPercent` of fractions, `null` gives an em dash);
`useQueryState` (parse/serialise typed state, defaults omitted from the URL, invalid values fall back to defaults);
date-range validation helpers of the Overview and Forecast composables (min 2026-09-23 / 2026-09-24, max 92 days, max tomorrow);
scenario state helpers (step 0.5 rounding, clamp, `holiday` enum, cloud cap); consent composable (cookie states);
`server/utils/api.ts` error mapping (422 stays 422, 503 and network error give 503 `{error, source}`; mock `$fetch`);
i18n: en and de `pages.json`/`story.json`/`common.json` have identical key sets (walk both trees).
If a helper cannot be imported without Nuxt auto-imports, report it as a bug for P6/P7 (do not edit app code).
Commands that must pass: `docker run --rm -v "$PWD/web":/app -w /app node:22-alpine npm run test` and `... npm run lint`.
`git add web/tests`.

### P10 integration
Owns: `Makefile`, `docker-compose.ui.yaml` (new), `.github/workflows/ci.yml`, `.github/workflows/publish-image.yml`,
`README.md`, `docs/diagrams/ui.mmd`, `docs/architecture.md`, `.env.example` (only to add `NUXT_*` comments if needed),
`.gitignore` (add `secrets/winterload-ui.json` only if `secrets/` is not already ignored). Dependencies: P3, P4, P6.
1. `docker-compose.ui.yaml` (standalone, no Kestra/SeaweedFS includes): service `api` (`build: {context: ., target: api}`, image
   `winterload-api`, env `OFFLINE_STORAGE=bigquery`, `BIGQUERY_DATASET=winterload`, `GCP_PROJECT_ID`/`BIGQUERY_LOCATION` from `.env`,
   `MLFLOW_TRACKING_URI=https://mlflow.darker.dev`, `GOOGLE_APPLICATION_CREDENTIALS=/app/secrets/winterload-ui.json`, no MLflow
   credentials; read-only volume `./secrets:/app/secrets:ro`; health check `/healthz`; check `src/winterload/config.py` for
   other fields that fail at import and set them or pass `env_file: .env`), service `web` (`build: {context: web, target: dev}`,
   `volumes: ["./web:/app", "web_node_modules:/app/node_modules"]`, `NUXT_API_BASE=http://api:8000`, `ports: ["3000:3000"]`,
   `depends_on: api healthy`). Local dev reads production BigQuery with the read-only key and the public MLflow.
2. `Makefile` section "Web UI": `ui-dev` (`docker compose -f docker-compose.ui.yaml up --build`), `ui-down`,
   `ui-build` (`docker build --target api -t winterload-api .` and `docker build --target production -t winterload-web web`),
   `ui-lint` (the `docker run ... npm run lint` and `... npm run test` commands), and
   `ui-key` modelled on `make secrets`: `@mkdir -p secrets`; `umask 077`; write
   `terraform -chdir=infra output -raw ui_service_account_key | base64 -d > secrets/winterload-ui.json`; then store the file
   as a 1Password Document in vault `srv67`: `op document create secrets/winterload-ui.json --vault srv67 --title winterload-ui-gcp --file-name winterload-ui.json`
   or `op document edit winterload-ui-gcp secrets/winterload-ui.json --vault srv67` when it exists (check with `op document get winterload-ui-gcp --vault srv67 >/dev/null`). Echo the item name,
   never the key. The key never appears in argv. Add the target to `.PHONY`.
3. `ci.yml`: job `test` runs `uv sync --locked --group api` (so the API tests import FastAPI); new job `web` (checkout,
   `docker run --rm -v "$PWD/web":/app -w /app node:22-alpine sh -c "npm ci && npm run lint && npm run test && npm run build"`);
   job `image` also builds `target: api` (`docker/build-push-action` with `target: api`, `push: false`) and `web/` (`context: web`,
   `target: production`, `push: false`). Keep action versions as in the file.
4. `publish-image.yml`: after the existing step add two more `build-push-action` steps: `target: api` to
   `ghcr.io/d4rkmindz/hslu-winterload-api` and `context: web`, `target: production` to `ghcr.io/d4rkmindz/hslu-winterload-web`,
   each tagged `:latest` and `:${{ env.SHA }}`, `platforms: linux/amd64`, GHA cache scope per image
   (`cache-from: type=gha,scope=api`...). Update the header comment. Important: the existing step builds the default final
   stage (`pipeline`, see P4); do not set `target` there.
5. `docs/diagrams/ui.mmd` (Mermaid `flowchart LR`: Browser -> edge nginx (30 r/m on /api/) -> Nuxt web (BFF) -> FastAPI api
   -> BigQuery (read-only SA) and public MLflow via mlflow-public nginx; GA4 after consent). `docs/architecture.md`: short
   "UI" section embedding `media/diagrams/ui.svg` exactly like the other diagrams there (copy their image syntax; no inline
   Mermaid). `README.md`: section "UI" after "Inference": what it is, `make ui-key`, `make ui-dev`, env variables
   (`NUXT_API_BASE`, `NUXT_PUBLIC_GTAG_ID`), endpoints list from section 2, the test-year guard, read-only SA.
6. Commands that must pass (each once): `make charts` (renders diagrams, needs Docker), `uv run pytest`, `uv run ruff check .`,
   `docker compose -f docker-compose.ui.yaml config` (syntax only), `make -n ui-key ui-build ui-dev` (dry run; never run `ui-key` for real).
7. `git add` the owned paths, including the rendered `docs/media/diagrams/ui.svg`.

### P11 srv67 stack winterload-ui (needs U4: images on GHCR)
Repo `/Users/bjorn/code/infrastructure/srv67`, branch `winterload-ui` (continue, or `winterload-ui-stack` if P1 is merged).
Owns: `stacks/winterload-ui/` (new), `services.yml`. Dependencies: U4, U5 (optional), P1 merged (U2).
1. Digests: `docker buildx imagetools inspect ghcr.io/d4rkmindz/hslu-winterload-api:latest` and `...-web:latest` (once each;
   use the printed `Digest:`). Pin as `image: ghcr.io/d4rkmindz/hslu-winterload-api:latest@sha256:<digest>`.
2. Copy `stacks/homarr/` layout: `compose.yaml` (services `api` and `web`, `restart: unless-stopped`, both on network `edge`
   (`external: true`, as homarr); `api` env `OFFLINE_STORAGE=bigquery`, `BIGQUERY_DATASET`, `GCP_PROJECT_ID`,
   `BIGQUERY_LOCATION`, `MLFLOW_TRACKING_URI=https://mlflow.darker.dev`, `GOOGLE_APPLICATION_CREDENTIALS=/run/secrets/gcp_ui_key`,
   `secrets: [gcp_ui_key]` (compose `secrets:` with `file: ./gcp-ui-key.json`), `extra_hosts: ["mlflow.darker.dev:host-gateway"]`
   as homarr does for identity.darker.dev (so the call stays on srv67's nginx); `web` env `NUXT_API_BASE=http://api:8000`,
   `NUXT_PUBLIC_GTAG_ID=${WINTERLOAD_GTAG_ID:-}`, `TZ=Europe/Zurich`; no published ports needed beyond `127.0.0.1:${WINTERLOAD_WEB_PORT:-3000}:3000`
   for local runs; `read_only: true`, `tmpfs: /tmp` where the images allow it, `healthcheck` from the images),
   `Makefile` (`env`, `networks`, `up`, `down`, `logs` like homarr's; `env` also writes `gcp-ui-key.json` via
   `umask 077; op document get winterload-ui-gcp --vault srv67 --out-file gcp-ui-key.json`), `.env.tpl` (refs only: `WINTERLOAD_GTAG_ID=op://srv67/winterload-ga/credential`, `GCP_PROJECT_ID=...`, `BIGQUERY_LOCATION=europe-west6`;
   no comments containing `op://`), `scripts/render-env.sh` (copy homarr's), `.gitignore` (`.env`, `.env.rendered`, `gcp-ui-key.json`).
   Resolve the exact item and field names with the user's U3/U5 results (the item `winterload-ui-gcp` from `make ui-key`).
3. `services.yml`: new service `winterload-ui` (`path: stacks/winterload-ui`, `setup: make up`, domains
   `winterload.darker.dev: {to: web:3000, access: public, api_paths: [/api/]}`), formatted like the homarr entry. The container
   name of the web service must be `web` or the entry's `to:` must name the real container (`winterload-web:3000`);
   container names must be unique on `edge`: name them `winterload-api` and `winterload-web` and use `to: winterload-web:3000`.
4. Check (once): `docker compose -f stacks/winterload-ui/compose.yaml config` with dummy env values, the repo's `make lint`/`make test`
   if present, `ansible-playbook --syntax-check` only. Never deploy.
5. `git add` the owned paths. Report the pinned digests.

## 4. User actions, in order

- **U1** (anytime, before P2) In the ml.darker.dev admin UI, give group `mlflow-public` `READ` on experiments `^winterload.*$`
  and `READ` on registered models `^winterload.*$`. Nothing else.
- **U2** After P1: review the srv67 diff on branch `winterload-ui`, sign-commit it (`git commit -S`), merge, let converge apply it.
  Then run P2.
- **U3** After P3 and P10, in `/Users/bjorn/code/ai/26H.MLOPS-winterload`: `make tf-apply` (review the plan: the SA, two IAM
  bindings, one key), then `make ui-key` (writes `secrets/winterload-ui.json` and the 1Password item `winterload-ui-gcp` in vault
  `srv67`).
- **U4** Review and sign-commit the winterload repo changes, push to `main`. CI passes, `publish-image.yml` publishes the three
  images (`hslu-winterload`, `-api`, `-web`). Check `https://github.com/D4rkMindz?tab=packages` and make the two new packages
  public if srv67 pulls them without a login (or log srv67 in to ghcr.io).
- **U5** Create a GA4 property for winterload.darker.dev, copy the measurement ID (`G-XXXXXXX`) into 1Password
  (`srv67/winterload-ga`, field `credential`). Skip it to run without tracking.
- **U6** Review, sign-commit and merge P11 in srv67; converge deploys `stacks/winterload-ui` and the route. Check DNS for
  `winterload.darker.dev` and its certificate (the edge role issues it through DNS-01 as for the other hosts; confirm in srv67's docs).
- **U7** Review the en/de story text (`web/i18n/locales/{en,de}/story.json`, keys marked `_draft`), fix wording, remove `_draft`.

## 5. Acceptance checklist

- [ ] https://winterload.darker.dev loads in a private window without any login; all five pages render in en and de; the language
      follows the browser first, then the cookie, with the header switch; dark mode toggle works with no flash on load.
- [ ] Overview shows actual vs champion/challenger/baseline for the last 7 days plus tomorrow; the date picker cannot go before
      2026-09-23 or beyond 92 days; KPIs, freshness, weather and heatmap each load or show their own message.
- [ ] Forecast: `day=2026-09-23` and `day=2026-09-22` are refused (422 from the API, a message in the UI), 2026-09-24 works;
      what-if bounds enforced (offset -10..10 step 0.5, scales 0..200, cloud capped at 100); in-sample days are labelled;
      missing inputs and skipped hours are marked; contributions sum to the prediction; compare-day works; the URL reproduces the view.
- [ ] Model page shows the champion version with `holdout_mape`, `promoted_at`, `training_end`, the drift latest and the history,
      with links to mlflow.darker.dev.
- [ ] Runs page lists scheduled and manual runs with Kestra execution IDs as plain text.
- [ ] With BigQuery or MLflow made unreachable (stop the api container's network or set a bad URI locally), each section shows
      its message and the page still renders; the API answers 503 `{"error", "source"}`.
- [ ] `curl` of `https://winterload.darker.dev/api/overview/kpis` 40 times within a minute returns 429 after about 30 plus burst 20;
      pages stay usable at normal speed.
- [ ] No write credentials anywhere: the SA has only `bigquery.jobUser` and `bigquery.dataViewer`; the API has no non-GET routes;
      anonymous `mlflow.darker.dev` cannot read non-winterload experiments (P2 step 4: 403) nor write; `secrets/` and `.env` stay
      untracked; no key in any image layer (`docker history`).
- [ ] Without `NUXT_PUBLIC_GTAG_ID` no banner and no Google request; with it, no request to Google before "Accept"; "Cookie settings"
      in the footer changes the decision.
- [ ] Axe or Lighthouse accessibility score of 100 on every page in light and dark; keyboard-only use of every control and chart
      toggle; focus visible; contrast AA; charts have text alternatives and the colour palette also passes a deuteranopia simulation.
- [ ] Fonts load from the site itself (no `fonts.googleapis.com`, no `fonts.gstatic.com` in the network log).
- [ ] CI is green: `test` (with the api group), `web` (lint, vitest, build) and `image` (default, `api` and `web` builds);
      `uv run pytest` includes `tests/test_architecture.py` unchanged; `make charts` renders `ui.svg`.
- [ ] Renovate opens a PR for a new `hslu-winterload-*` digest at any time, never automerged.
