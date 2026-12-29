"""The champion on the MLflow Model Registry, and run tracking. winterload.forecast.lifecycle.champion says what
the two aliases mean. Run tracking lives here too, because `promote` logs its models into the active run.

Each stage logs to its own experiment (TRAINING_EXPERIMENT, ...), and every run carries the commit of the
code that ran it. MLFLOW_TRACKING_URI picks the server: the local docker compose MLflow, ml.darker.dev, or a
proxy in front of it on atc.darker.dev and note.darker.dev.
"""

import contextlib
import datetime as dt
import hashlib
import json
import sys
import tempfile
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import mlflow
import pandas as pd
from mlflow import MlflowClient
from mlflow.exceptions import MlflowException

from winterload.errors import StageError
from winterload.forecast.features.dataset import TARGET_COLUMN
from winterload.forecast.lifecycle.champion import ChampionRecord
from winterload.forecast.lifecycle.final_test import TrackedRun
from winterload.forecast.model.preliminary import PreliminaryModel

# Logged datasets only record their schema, never serve as a model signature, so MLflow's hint about integer
# columns that can't hold missing values doesn't apply. It would show up as a warning in every Kestra run.
warnings.filterwarnings("ignore", message="Hint: Inferred schema contains integer column", category=UserWarning)

TRAINING_EXPERIMENT = "winterload/training"
TUNING_EXPERIMENT = "winterload/tuning"
MONITORING_EXPERIMENT = "winterload/monitoring"
STUDIES_EXPERIMENT = "winterload/studies"

REGISTERED_MODEL_NAME = "winterload-load-forecast"
EVALUATION_ALIAS = "champion_eval"
SERVING_ALIAS = "champion"
CHALLENGER_ALIAS = "challenger"
# MLflow's error codes for an unknown alias and an unknown registered model.
NOT_REGISTERED_YET = ("INVALID_PARAMETER_VALUE", "RESOURCE_DOES_NOT_EXIST")
SKOPS_TRUSTED_TYPES = ["collections.OrderedDict", "lightgbm.basic.Booster", "lightgbm.sklearn.LGBMRegressor"]
GIT_SHA_TAG = "git_sha"
# The tag the MLflow UI shows as the run's source commit
SOURCE_COMMIT_TAG = "mlflow.source.git.commit"
# On champion_eval versions: the end of the data it trained on, the drift report's reference
TRAINING_END_TAG = "training_end"
# On comparison runs: whether the data gate let the run register a model
DATA_GATE_TAG = "data_gate"
DATA_GATE_BLOCKED = "blocked"


class TrackingUnavailable(StageError):
    """The MLflow server can't be reached, or refuses the credentials."""


class RunNotFound(StageError):
    """The MLflow server is up, but holds no run with that ID."""


class ModelNotRegistered(StageError):
    """The registry holds no model under that alias yet."""


class UntraceableModel(StageError):
    """A model would be registered without the commit of its code."""


@dataclass(frozen=True)
class ServingInfo:
    """What the UI shows about the model behind the `champion` alias, read without loading the model."""
    version: str
    model_id: str
    created_at: dt.datetime
    tags: dict[str, str]
    training_end: dt.date | None
    training_end_source: str | None
    holdout_mape: float | None
    promoted_at: str | None


class ChampionRepository:
    def __init__(self, tracking_uri: str, git_sha: str = "local") -> None:
        mlflow.set_tracking_uri(tracking_uri)
        self._tracking_uri = tracking_uri
        self._client = MlflowClient()
        self._git_sha = git_sha
        self._check_reachable()

    def _check_reachable(self) -> None:
        try:
            self._client.search_experiments(max_results=1)
        except (MlflowException, OSError) as error:
            raise TrackingUnavailable(
                f"MLflow at {self._tracking_uri} is not reachable ({type(error).__name__}: {error}). Start it "
                "(`docker compose ... up -d mlflow`) or check MLFLOW_TRACKING_URI and, for ml.darker.dev, "
                "MLFLOW_TRACKING_USERNAME/MLFLOW_TRACKING_PASSWORD."
            ) from error

    def run(self, name: str, experiment: str, nested: bool = False) -> mlflow.ActiveRun:
        """Use as a context manager around `log`, `promote`, `replace_serving_model` and
        `register_challenger`. A nested run stays in its parent's experiment."""
        if not nested:
            mlflow.set_experiment(experiment)
        tags = {GIT_SHA_TAG: self._git_sha}
        if self._git_sha != "local":
            tags[SOURCE_COMMIT_TAG] = self._git_sha.removesuffix("-dirty")
        return mlflow.start_run(run_name=name, nested=nested, tags=tags)

    @staticmethod
    def active_run_id() -> str:
        return mlflow.active_run().info.run_id

    def log(self, params: dict[str, Any], metrics: dict[str, float],
            datasets: dict[str, pd.DataFrame] | None = None) -> None:
        """`datasets` shows up in the run's Datasets: name, row count, schema and digest per frame, with the
        name as its context (train, validation, ...). The rows themselves stay in the offline store."""
        mlflow.log_params(params)
        mlflow.log_metrics(metrics)
        for name, frame in (datasets or {}).items():
            mlflow.log_input(mlflow.data.from_pandas(frame, name=name, targets=TARGET_COLUMN), context=name)

    def tag(self, tags: dict[str, Any]) -> None:
        mlflow.set_tags({key: str(value) for key, value in tags.items()})

    def log_text(self, text: str, artifact_file: str) -> None:
        mlflow.log_text(text, artifact_file)

    def log_dict(self, data: dict[str, Any], artifact_file: str) -> None:
        # default=str: Evidently's dicts hold numpy numbers and dates
        mlflow.log_text(json.dumps(data, indent=2, default=str), artifact_file)

    def log_artifact(self, local_path: str) -> None:
        mlflow.log_artifact(local_path)

    def log_training_data(self, frame: pd.DataFrame, name: str) -> str:
        """Stores the exact rows a model was fit on with the run, so a later forced backfill can't change what the
        model saw (MS3 review E2). Returns the file's SHA-256 and tags the run with it."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / f"{name}.parquet"
            frame.to_parquet(path, index=False)
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            mlflow.log_artifact(str(path), "training_data")
        self.tag({f"{name}_sha256": digest})
        return digest

    def log_unregistered_model(self, model: PreliminaryModel, name: str) -> None:
        mlflow.lightgbm.log_model(model.estimator, name=name, serialization_format="skops",
                                  skops_trusted_types=SKOPS_TRUSTED_TYPES)

    def get_run(self, run_id: str) -> TrackedRun:
        try:
            run = self._client.get_run(run_id)
        except MlflowException as error:
            if error.error_code in ("RESOURCE_DOES_NOT_EXIST", "INVALID_PARAMETER_VALUE"):
                raise RunNotFound(f"MLflow at {self._tracking_uri} has no run {run_id!r}.") from error
            raise
        return TrackedRun(run_id=run.info.run_id, params=dict(run.data.params), metrics=dict(run.data.metrics),
                          tags=dict(run.data.tags))

    def finished_run_since(self, name: str, experiment: str, since: dt.datetime) -> str | None:
        """The ID of the newest finished run called `name` that started at or after `since`, or None. A run whose data
        gate blocked does not count, so a retry with repaired data still compares."""
        found = self._client.get_experiment_by_name(experiment)
        if found is None:
            return None
        runs = self._client.search_runs(
            [found.experiment_id],
            filter_string=f"attributes.run_name = '{name}' AND attributes.status = 'FINISHED' "
                          f"AND attributes.start_time >= {int(since.timestamp() * 1000)}",
            max_results=20, order_by=["attributes.start_time DESC"],
        )
        # Filtered here: MLflow's `!=` on a tag also drops the runs that lack the tag, as all older runs do.
        return next((run.info.run_id for run in runs if run.data.tags.get(DATA_GATE_TAG) != DATA_GATE_BLOCKED), None)

    def runs_since(self, experiment: str, since: dt.datetime) -> pd.DataFrame:
        """Every run of `experiment` that started at or after `since`. Empty if the experiment does not exist."""
        columns = ["run_id", "run_name", "started_at", "status", "promoted"]
        found = self._client.get_experiment_by_name(experiment)
        if found is None:
            return pd.DataFrame(columns=columns)
        runs = self._client.search_runs(
            [found.experiment_id], filter_string=f"attributes.start_time >= {int(since.timestamp() * 1000)}",
            max_results=1000, order_by=["attributes.start_time ASC"])
        return pd.DataFrame([{
            "run_id": run.info.run_id, "run_name": run.info.run_name,
            "started_at": dt.datetime.fromtimestamp(run.info.start_time / 1000, dt.UTC).isoformat(),
            "status": run.info.status, "promoted": run.data.params.get("promoted", ""),
        } for run in runs], columns=columns)

    def runs_table(self, experiments: list[str], since: dt.datetime) -> pd.DataFrame:
        """Every run of `experiments` that started at or after `since`, nested trials included, one row per run with
        an `experiment` column and MLflow's `params.*`, `metrics.*` and `tags.*` columns. Feeds the charts."""
        found = {exp.experiment_id: exp.name for name in experiments
                 if (exp := self._client.get_experiment_by_name(name)) is not None}
        if not found:
            return pd.DataFrame()
        runs = mlflow.search_runs(list(found), max_results=50000, order_by=["attributes.start_time ASC"],
                                  filter_string=f"attributes.start_time >= {int(since.timestamp() * 1000)}")
        # The source name holds the local checkout path of runs started from a laptop.
        runs = runs.drop(columns=["artifact_uri", "tags.mlflow.source.name"], errors="ignore")
        return runs.assign(experiment=runs["experiment_id"].map(found))

    def load_champion(self) -> ChampionRecord | None:
        """The current champion, or None if no run has promoted one yet."""
        try:
            version = self._client.get_model_version_by_alias(REGISTERED_MODEL_NAME, EVALUATION_ALIAS)
        except MlflowException as error:
            if error.error_code in NOT_REGISTERED_YET:
                return None
            raise
        return ChampionRecord(
            evaluation_model=self._load(EVALUATION_ALIAS),
            holdout_mape=float(version.tags["holdout_mape"]),
            promoted_at=version.tags["promoted_at"],
            training_end=self._training_end(version),
        )

    def _training_end(self, version: Any) -> dt.date | None:
        """Versions promoted before the tag existed: the promoting run's holdout start."""
        if TRAINING_END_TAG in version.tags:
            return dt.date.fromisoformat(version.tags[TRAINING_END_TAG])
        if version.run_id is None:
            return None
        holdout_start = self._client.get_run(version.run_id).data.params.get("holdout_start")
        return dt.date.fromisoformat(holdout_start) if holdout_start else None

    def serving_info(self) -> ServingInfo:
        """The serving version's metadata. `holdout_mape` and `promoted_at` fall back to the `champion_eval`
        version's tags, and `training_end` to the creation date, for versions registered before the tags."""
        try:
            version = self._client.get_model_version_by_alias(REGISTERED_MODEL_NAME, SERVING_ALIAS)
            tags = dict(version.tags)
            if "holdout_mape" not in tags or "promoted_at" not in tags:
                try:
                    evaluation = self._client.get_model_version_by_alias(REGISTERED_MODEL_NAME, EVALUATION_ALIAS)
                except MlflowException as error:
                    if error.error_code not in NOT_REGISTERED_YET:
                        raise
                else:
                    tags = dict(evaluation.tags) | tags
        except MlflowException as error:
            if error.error_code in NOT_REGISTERED_YET:
                raise ModelNotRegistered(
                    f"{REGISTERED_MODEL_NAME} has no alias {SERVING_ALIAS!r} on {self._tracking_uri} yet."
                ) from error
            raise TrackingUnavailable(f"MLflow at {self._tracking_uri} could not describe {SERVING_ALIAS!r}: "
                                      f"{error}") from error
        except OSError as error:
            raise TrackingUnavailable(f"MLflow at {self._tracking_uri} could not describe {SERVING_ALIAS!r}: "
                                      f"{error}") from error
        created_at = dt.datetime.fromtimestamp(version.creation_timestamp / 1000, dt.UTC)
        if TRAINING_END_TAG in version.tags:
            training_end, source = dt.date.fromisoformat(version.tags[TRAINING_END_TAG]), "tag"
        else:
            training_end, source = created_at.date(), "created_at"
        holdout_mape = tags.get("holdout_mape")
        return ServingInfo(
            version=str(version.version), model_id=f"{REGISTERED_MODEL_NAME}/{version.version}",
            created_at=created_at, tags=dict(version.tags), training_end=training_end, training_end_source=source,
            holdout_mape=float(holdout_mape) if holdout_mape is not None else None,
            promoted_at=tags.get("promoted_at"),
        )

    def load_serving_model(self) -> PreliminaryModel:
        return self._load(SERVING_ALIAS)

    def promote(self, evaluation_model: PreliminaryModel, serving_model: PreliminaryModel,
                holdout_mape: float, promoted_at: dt.datetime, training_end: dt.date,
                serving_training_end: dt.date | None = None) -> str:
        version = self._register(evaluation_model, "evaluation_model")
        self._client.set_model_version_tag(REGISTERED_MODEL_NAME, version, "holdout_mape", str(holdout_mape))
        self._client.set_model_version_tag(REGISTERED_MODEL_NAME, version, "promoted_at", promoted_at.isoformat())
        self._client.set_model_version_tag(REGISTERED_MODEL_NAME, version, TRAINING_END_TAG, training_end.isoformat())
        self._client.set_registered_model_alias(REGISTERED_MODEL_NAME, EVALUATION_ALIAS, version)
        return self.replace_serving_model(serving_model, serving_training_end)

    def replace_serving_model(self, serving_model: PreliminaryModel, training_end: dt.date | None = None,
                              holdout_mape: float | None = None) -> str:
        """`training_end` is the exclusive end of the data the serving model was fit on; the UI labels forecasts
        for days before it as in-sample. `holdout_mape` is a kept champion's score in the newest comparison; without
        it the UI shows the score of the promotion, which can be weeks old."""
        version = self._register(serving_model, "serving_model")
        if training_end is not None:
            self._client.set_model_version_tag(REGISTERED_MODEL_NAME, version, TRAINING_END_TAG,
                                               training_end.isoformat())
        if holdout_mape is not None:
            self._client.set_model_version_tag(REGISTERED_MODEL_NAME, version, "holdout_mape", str(holdout_mape))
        self._client.set_registered_model_alias(REGISTERED_MODEL_NAME, SERVING_ALIAS, version)
        return version

    def register_challenger(self, challenger: PreliminaryModel) -> str:
        """Registers the losing challenger, refit on all data, under the alias `challenger` for inference."""
        version = self._register(challenger, "challenger_model")
        self.point_challenger_at(version)
        return version

    def point_challenger_at(self, version: str) -> None:
        """After a promotion the challenger is the champion, so both aliases name the same version."""
        self._client.set_registered_model_alias(REGISTERED_MODEL_NAME, CHALLENGER_ALIAS, version)

    def load_model(self, alias: str) -> tuple[PreliminaryModel, str]:
        """The model behind `alias` and its model_id `<registered name>/<version>`. Loads by version, so a
        promotion between the two calls can't hand back a different model than the id names."""
        try:
            version = self._client.get_model_version_by_alias(REGISTERED_MODEL_NAME, alias)
            estimator = mlflow.lightgbm.load_model(f"models:/{REGISTERED_MODEL_NAME}/{version.version}")
        except MlflowException as error:
            if error.error_code in NOT_REGISTERED_YET:
                raise ModelNotRegistered(
                    f"{REGISTERED_MODEL_NAME} has no alias {alias!r} on {self._tracking_uri} yet. "
                    "champion_challenger sets `champion` and `challenger`."
                ) from error
            raise TrackingUnavailable(f"MLflow at {self._tracking_uri} could not load {alias!r}: {error}") from error
        except OSError as error:
            raise TrackingUnavailable(f"MLflow at {self._tracking_uri} could not load {alias!r}: {error}") from error
        return PreliminaryModel.from_estimator(estimator), f"{REGISTERED_MODEL_NAME}/{version.version}"

    def _register(self, model: PreliminaryModel, name: str) -> str:
        if self._git_sha == "local":
            raise UntraceableModel(
                f"Refusing to register {REGISTERED_MODEL_NAME}: the code version is unknown (GIT_SHA is 'local' and "
                "there is no git checkout). Build the image with `make build`, or run from a clone.")
        # MLflow prints its registration notices ("Created version '3' ...") straight to sys.stderr, not through
        # logging, so Kestra would show them as errors. Logging handlers keep the stderr they were created with.
        with contextlib.redirect_stderr(sys.stdout):
            info = mlflow.lightgbm.log_model(
                model.estimator,
                name=name,
                registered_model_name=REGISTERED_MODEL_NAME,
                serialization_format="skops",
                skops_trusted_types=SKOPS_TRUSTED_TYPES,
            )
        return str(info.registered_model_version)

    def _load(self, alias: str) -> PreliminaryModel:
        return PreliminaryModel.from_estimator(mlflow.lightgbm.load_model(f"models:/{REGISTERED_MODEL_NAME}@{alias}"))
