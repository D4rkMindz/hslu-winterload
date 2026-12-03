"""Draws the charts of docs/architecture.md from the run evidence in docs/runs (`make charts`, also part of
`make evidence`). Reads only the committed CSVs, so anyone can redraw them without MLflow or Kestra access.

A chart whose runs don't exist yet (no final test, no drift report) is skipped with one log line.
"""

import datetime as dt
import logging
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.dates import AutoDateLocator, ConciseDateFormatter
from matplotlib.figure import Figure
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter, NullFormatter

from winterload.config import PROJECT_ROOT
from winterload.forecast.model.tuned import TUNING_RUN_ID
from winterload.repository.factory import evidence_repository

logger = logging.getLogger(__name__)

OUT_DIR = PROJECT_ROOT / "docs" / "media" / "runs"
# The dataviz reference palette: categorical slots 1-3, a neutral for baselines and references, status colours.
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
GRAY, LIGHT, TEXT, MUTED, GRID = "#8c8c8c", "#efefef", "#191919", "#666666", "#e6e6e6"
STATUS = {"SUCCESS": "#0aac23", "WARNING": "#fbb315", "FAILED": "#dc3c3d", "missing": "#ffffff"}
# Shortest exact label: 0.125 -> "12.5%", 0.07 -> "7%". A fixed number of decimals rounds ticks to wrong values.
PERCENT = FuncFormatter(lambda value, _: f"{value * 100:.4g}%")
TUNED_PARAMS = {"n_estimators": True, "learning_rate": True, "num_leaves": True, "min_child_samples": True,
                "subsample": False, "colsample_bytree": False, "reg_lambda": True}  # name: log scale
# The variant each study kept (notebooks/training/feature_study.ipynb, README "Forecast inputs").
CHOSEN = {"feature_groups": "load+calendar+weather", "holiday_features": "share",
          "weather_weights": "equal weights", "model_settings": "defaults, 100 trees"}


def _style(ax, percent: bool = True) -> None:
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.grid(axis="y", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED, labelsize=9)
    if percent:
        ax.yaxis.set_major_formatter(PERCENT)


def _dates(ax, days: pd.Series) -> None:
    """Readable date ticks, and a week of room around a single day."""
    locator = AutoDateLocator(maxticks=10)
    ax.xaxis.set_major_locator(locator)
    ax.xaxis.set_major_formatter(ConciseDateFormatter(locator))
    margin = dt.timedelta(days=3)
    ax.set_xlim(pd.Timestamp(days.min()) - margin, pd.Timestamp(days.max()) + margin)


def _top(runs: pd.DataFrame, name: str) -> pd.DataFrame:
    """The parent runs called `name`, oldest first."""
    top = runs[(runs["tags.mlflow.runName"] == name) & runs["tags.mlflow.parentRunId"].isna()]
    return top.sort_values("start_time", kind="stable")


def _trials(runs: pd.DataFrame, parent: str) -> pd.DataFrame:
    trials = runs[runs["tags.mlflow.parentRunId"] == parent]
    return trials.assign(trial=trials["params.trial"].astype(int)).sort_values("trial")


def _committed(tunings: pd.DataFrame) -> pd.Series:
    """The tuning run behind TUNED_SETTINGS, or the newest one."""
    committed = tunings[tunings["run_id"] == TUNING_RUN_ID]
    return (committed if len(committed) else tunings).iloc[-1]


def _day(value) -> dt.date:
    return pd.Timestamp(value).date()


def _clip_top(ax, x, y, top: float) -> None:
    """Draws the values above `top` as a triangle on the top edge with their value, so outliers don't squash the
    rest of the axis."""
    over = pd.Series(np.asarray(y, dtype=float), index=pd.Index(x)).dropna()
    over = over[over > top]
    ax.scatter(over.index, [top] * len(over), marker="^", s=50, color=TEXT, clip_on=False, zorder=5)
    for xi, value in over.items():
        ax.annotate(f"{value:.1%}", (xi, top), xytext=(6, -3), textcoords="offset points", ha="left", fontsize=7,
                    color=TEXT, annotation_clip=False)


def tuning_trials(runs: pd.DataFrame) -> Figure | None:
    tunings = _top(runs, "tuning")
    if tunings.empty:
        return None
    run = _committed(tunings)
    trials = _trials(runs, run["run_id"])
    done, pruned = trials[trials["tags.state"] == "complete"], trials[trials["tags.state"] == "pruned"]
    fig = Figure(figsize=(10, 4.6), layout="constrained")
    ax, strip = fig.subplots(2, 1, sharex=True, height_ratios=[5, 1])
    for _, other in tunings[tunings["run_id"] != run["run_id"]].iterrows():
        rest = _trials(runs, other["run_id"])
        rest = rest[rest["tags.state"] == "complete"]
        ax.step(rest["trial"], rest["metrics.mean_fold_mape"].cummin(), where="post", color=GRAY, linewidth=1,
                label="best so far, the other tuning runs" if other.name == tunings.index[0] else None)
    baseline = run["metrics.baseline_fold_mape"]
    ax.axhline(baseline, color=GRAY, linewidth=1)
    ax.text(0, baseline, f" seasonal-naive baseline on the same folds {baseline:.2%}", color=MUTED, fontsize=8,
            va="bottom")
    ax.scatter(done["trial"], done["metrics.mean_fold_mape"], s=24, color=BLUE,
               label="completed trial: mean of 6 folds")
    ax.step(done["trial"], done["metrics.mean_fold_mape"].cummin(), where="post", color=BLUE, linewidth=2,
            label="best so far")
    best = done["metrics.mean_fold_mape"].min()
    first = done.iloc[0]
    ax.annotate(f"LightGBM defaults {first['metrics.mean_fold_mape']:.2%}",
                (first["trial"], first["metrics.mean_fold_mape"]), xytext=(6, 4), textcoords="offset points",
                fontsize=8, color=TEXT)
    ax.annotate(f"best {best:.2%}", (done["trial"].max(), best), xytext=(0, -12), textcoords="offset points",
                fontsize=8, color=TEXT, ha="right")
    ax.set_ylabel("mean MAPE over the 6 folds", fontsize=9, color=MUTED)
    ax.legend(fontsize=8, frameon=False, loc="upper right")
    _style(ax)
    after = pruned["tags.pruned_after_folds"].astype(float)
    strip.scatter(pruned["trial"], after, marker="|", s=60, color=ORANGE)
    strip.set_yticks([after.min(), after.max()])
    strip.set_ylim(0, 7)
    strip.set_ylabel("folds run", fontsize=8, color=MUTED)
    strip.set_xlabel("trial", fontsize=9, color=MUTED)
    strip.set_title(f"{len(pruned)} pruned trials (stopped after the folds shown; their partial means are not "
                    "comparable with the 6-fold mean above)", fontsize=8, color=MUTED, loc="left")
    _style(strip, percent=False)
    others = ", ".join(f"{r['run_id'][:7]} ({int(r['params.trials'])})" for _, r in tunings.iterrows()
                       if r["run_id"] != run["run_id"])
    fig.suptitle(f"Tuning run {run['run_id'][:7]} (committed in tuned.py), {int(run['params.trials'])} trials. "
                 f"Other runs, same seed and folds: {others}", fontsize=10, color=TEXT, x=0.01, ha="left")
    return fig


def tuning_folds(runs: pd.DataFrame) -> Figure | None:
    tunings = _top(runs, "tuning")
    if tunings.empty:
        return None
    run = _committed(tunings)
    trials = _trials(runs, run["run_id"])
    defaults = trials[trials["trial"] == 0].iloc[0]
    best = trials[trials["trial"] == int(run["params.best_trial"])].iloc[0]
    folds = range(int(run["params.fold_count"]))
    first = pd.Timestamp(run["params.first_fold_start"])
    series = [("seasonal-naive baseline", GRAY, [run[f"metrics.baseline_fold_{i}_mape"] for i in folds]),
              ("LightGBM defaults (trial 0)", ORANGE, [defaults[f"metrics.fold_{i}_mape"] for i in folds]),
              (f"best trial ({int(best['trial'])})", BLUE, [best[f"metrics.fold_{i}_mape"] for i in folds])]
    fig = Figure(figsize=(9, 3.8), layout="constrained")
    ax = fig.subplots()
    width = 0.26
    for offset, (label, color, values) in zip((-width, 0, width), series, strict=True):
        ax.bar(np.array(folds) + offset, values, width=width - 0.03, color=color, label=label)
    ax.set_xticks(list(folds), [f"fold {i}\n~{first + pd.DateOffset(weeks=8 * i):%b %Y}" for i in folds])
    ax.set_ylabel("MAPE on the fold's 8 weeks", fontsize=9, color=MUTED)
    ax.legend(fontsize=8, frameon=False, ncols=3, loc="lower left", bbox_to_anchor=(0, 1.0))
    _style(ax)
    ax.set_title(f"Per fold: tuning run {run['run_id'][:7]} (folds start ~8 weeks apart; gaps in the data shift them)",
                 fontsize=10, color=TEXT, loc="left", pad=24)
    return fig


def tuning_params(runs: pd.DataFrame) -> Figure | None:
    tunings = _top(runs, "tuning")
    if tunings.empty:
        return None
    run = _committed(tunings)
    trials = _trials(runs, run["run_id"])
    done = trials[trials["tags.state"] == "complete"]
    best = done[done["trial"] == int(run["params.best_trial"])]
    defaults = done[done["trial"] == 0]
    fig = Figure(figsize=(12, 5.6), layout="constrained")
    axes = fig.subplots(2, 4, sharey=True)
    # Room for the defaults and a margin above them; the few worse trials go on the top edge.
    top = defaults["metrics.mean_fold_mape"].max() + (defaults["metrics.mean_fold_mape"].max() - best[
        "metrics.mean_fold_mape"].min())
    for ax, (name, log) in zip(axes.flat, TUNED_PARAMS.items(), strict=False):
        x = f"params.{name}"
        ax.scatter(done[x].astype(float), done["metrics.mean_fold_mape"], s=16, color=GRAY, label="complete trial")
        ax.scatter(defaults[x].astype(float), defaults["metrics.mean_fold_mape"], s=60, color=ORANGE,
                   edgecolors="white", linewidths=2, label="defaults (trial 0)")
        ax.scatter(best[x].astype(float), best["metrics.mean_fold_mape"], s=60, color=BLUE, edgecolors="white",
                   linewidths=2, label="best trial")
        _clip_top(ax, done[x].astype(float), done["metrics.mean_fold_mape"], top)
        ax.set_ylim(None, top)
        if log:
            ax.set_xscale("log")
            ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:g}"))
            ax.xaxis.set_minor_formatter(NullFormatter())
        ax.set_title(name, fontsize=9, color=TEXT, loc="left", pad=12)
        _style(ax)
    handles, labels = axes[0][0].get_legend_handles_labels()
    axes[1][3].axis("off")
    axes[1][3].legend(handles, labels, fontsize=9, frameon=False, loc="center")
    for row in axes:
        row[0].set_ylabel("mean fold MAPE", fontsize=9, color=MUTED)
    fig.suptitle(f"Search space of tuning run {run['run_id'][:7]}: each completed trial's setting against its score",
                 fontsize=11, color=TEXT, x=0.01, ha="left")
    return fig


def validation_gate(runs: pd.DataFrame) -> Figure | None:
    gated = _top(runs, "tuning").dropna(subset=["metrics.validation_mape"])
    if gated.empty:
        return None
    fig = Figure(figsize=(9, 1.2 + 0.55 * len(gated)), layout="constrained")
    ax = fig.subplots()
    labels = []
    for y, (_, run) in enumerate(gated.iterrows()):
        mark = " (committed)" if run["run_id"] == TUNING_RUN_ID else ""
        labels.append(f"{_day(run['start_time'])} {run['run_id'][:7]}, {int(run['params.trials'])} trials{mark}")
        ax.plot([run["metrics.target_mape"], run["metrics.preliminary_validation_mape"]], [y, y], color=GRID,
                linewidth=6, solid_capstyle="round", zorder=1)
        ax.scatter(run["metrics.preliminary_validation_mape"], y, s=70, color=GRAY, zorder=3,
                   label="untuned (defaults) on VALIDATION" if y == 0 else None)
        ax.scatter(run["metrics.target_mape"], y, s=160, marker="|", color=TEXT, linewidths=2, zorder=3,
                   label=f"target: 10% below untuned ({run['metrics.target_mape']:.2%})" if y == 0 else None)
        ax.scatter(run["metrics.validation_mape"], y, s=70, color=BLUE, edgecolors="white", linewidths=1.5, zorder=4,
                   label="tuned (best trial) on VALIDATION" if y == 0 else None)
        ax.annotate(f"{run['metrics.validation_mape']:.2%}", (run["metrics.validation_mape"], y), xytext=(0, 7),
                    textcoords="offset points", ha="center", fontsize=8, color=TEXT)
    ax.set_yticks(range(len(gated)), labels, fontsize=8)
    ax.set_ylim(-0.7, len(gated) - 0.3)
    ax.xaxis.set_major_formatter(PERCENT)
    _style(ax, percent=False)
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    ax.grid(axis="y", visible=False)
    fig.legend(fontsize=8, frameon=False, ncols=3, loc="outside upper left")
    ax.set_xlabel("MAPE on VALIDATION (2025-07-01 to 2025-09-23); left is better", fontsize=9, color=MUTED)
    return fig


def champion_challenger(runs: pd.DataFrame) -> Figure | None:
    compared = _top(runs, "champion_challenger")
    if compared.empty:
        return None
    fig = Figure(figsize=(10.5, 1.3 + 0.45 * len(compared)), layout="constrained")
    ax = fig.subplots()
    labels = []
    for y, (_, run) in enumerate(compared.iterrows()):
        champion, challenger = run["metrics.champion_mape"], run["metrics.challenger_mape"]
        promoted = str(run["params.promoted"]) == "True"
        verdict = "first champion" if pd.isna(champion) else ("promoted" if promoted else "kept champion")
        source = "default settings" if run["params.settings_source"] == "preliminary" else "tuned settings"
        started = pd.Timestamp(run["start_time"])
        labels.append(f"{started:%d.%m %H:%M}  holdout from {run['params.holdout_start']}")
        if not pd.isna(champion):
            ax.plot([champion, challenger], [y, y], color=GRID, linewidth=5, solid_capstyle="round", zorder=1)
            ax.scatter(champion, y, s=60, color=BLUE, zorder=3, label="champion, scored as @champion_eval")
        ax.scatter(challenger, y, s=60, color=ORANGE, edgecolors="white", linewidths=1.5, zorder=4,
                   label="challenger")
        ax.annotate(f"{verdict}, challenger with {source}", (np.nanmax([champion, challenger]), y),
                    xytext=(10, 0), textcoords="offset points", va="center", fontsize=8, color=TEXT)
    ax.set_yticks(range(len(compared)), labels, fontsize=8)
    ax.set_ylim(len(compared) - 0.5, -0.7)
    ax.xaxis.set_major_formatter(PERCENT)
    values = compared[["metrics.champion_mape", "metrics.challenger_mape"]].to_numpy(dtype=float)
    low, high = np.nanmin(values), np.nanmax(values)
    ax.set_xlim(low - 0.15 * (high - low) - 0.005, high + 0.9 * (high - low) + 0.02)
    _style(ax, percent=False)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    handles, names = ax.get_legend_handles_labels()
    first = {name: handle for handle, name in zip(handles, names, strict=True)}
    fig.legend(first.values(), first.keys(), fontsize=8, frameon=False, ncols=2, loc="outside upper left")
    ax.set_xlabel("MAPE on the 8-week holdout neither model trained on", fontsize=9, color=MUTED)
    return fig


def monitoring(runs: pd.DataFrame) -> Figure | None:
    monitored = _top(runs, "retrain_monitor")
    if monitored.empty:
        return None
    # One row per day, NaN on days without a run, so the lines break at gaps.
    daily = (monitored.assign(day=pd.to_datetime(monitored["params.reference_date"]))
             .drop_duplicates("day", keep="last").set_index("day"))
    daily = daily.reindex(pd.date_range(daily.index.min(), daily.index.max()))
    days = daily.index.to_series()
    fig = Figure(figsize=(9, 3.8), layout="constrained")
    ax = fig.subplots()
    ax.plot(days, daily["metrics.baseline_mape_7d"], color=GRAY, marker="o", linewidth=2,
            label="seasonal-naive baseline")
    ax.plot(days, daily["metrics.model_mape_7d"], color=BLUE, marker="o", linewidth=2, label="champion")
    ax.step(days, daily["metrics.threshold_mape_7d"], where="mid", color=TEXT, linewidth=1,
            label="retrain threshold, as logged (ratio x baseline)")
    retrain = daily[daily["params.retrain"].astype(str) == "True"]
    ax.scatter(retrain.index, retrain["metrics.model_mape_7d"].clip(upper=0.45), s=220, facecolors="none",
               edgecolors=TEXT, linewidths=1.2, label="a trigger fired: retrain", zorder=4)
    top = 0.45
    clipped = daily[daily[["metrics.baseline_mape_7d", "metrics.model_mape_7d"]].max(axis=1) > top]
    ax.scatter(clipped.index, [top] * len(clipped), marker="^", s=50, color=TEXT, clip_on=False, zorder=5)
    for i, (day, run) in enumerate(clipped.iterrows()):
        # Alternate the height, so the labels of neighbouring days don't overlap.
        ax.annotate(f"champion {run['metrics.model_mape_7d']:.0%}\nbaseline {run['metrics.baseline_mape_7d']:.0%}",
                    (day, top), xytext=(0, -26 - 24 * (i % 2)), textcoords="offset points", ha="center", fontsize=7,
                    color=TEXT)
    ax.set_ylim(0, top)
    ax.set_ylabel("MAPE over the 7 days before the run", fontsize=9, color=MUTED)
    ax.legend(fontsize=8, frameon=False, ncols=2, loc="lower left")
    _style(ax)
    _dates(ax, days)
    ax.set_title("Daily retrain monitor (above 45%: a triangle on the top edge with both values)", fontsize=10,
                 color=TEXT, loc="left", pad=10)
    return fig


def drift_columns(runs: pd.DataFrame) -> Figure | None:
    reports = _top(runs, "drift_report")
    if reports.empty:
        return None
    report = reports.iloc[-1]
    columns = [c.removeprefix("metrics.drifted.") for c in runs if c.startswith("metrics.drifted.")]
    rows = pd.DataFrame({"score": [report[f"metrics.score.{c}"] for c in columns],
                         "drifted": [report[f"metrics.drifted.{c}"] == 1 for c in columns],
                         "method": [str(report[f"params.method.{c}"]).split(" (")[0] for c in columns]},
                        index=columns).dropna(subset=["score"]).sort_values("score")
    fig = Figure(figsize=(8, 1.2 + 0.3 * len(rows)), layout="constrained")
    ax = fig.subplots()
    ax.barh([f"{c}  ({m})" for c, m in zip(rows.index, rows["method"], strict=True)], rows["score"],
            color=[BLUE if hit else GRAY for hit in rows["drifted"]], height=0.6)
    for y, value in enumerate(rows["score"]):
        ax.text(value, y, f" {value:.2f}", va="center", fontsize=8, color=TEXT)
    _style(ax, percent=False)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    ax.tick_params(axis="y", labelsize=8)
    ax.legend([Patch(color=BLUE), Patch(color=GRAY)], ["drifted (Evidently's per-column test)", "not drifted"],
              fontsize=8, frameon=False, loc="lower right")
    share = report["metrics.drift_share"]
    ax.set_title(f"Drift report {report['params.window_start']}..{report['params.window_end']}, reference "
                 f"{report['params.reference_kind']}\n{share:.0%} of the columns drifted (retrain from 50%)",
                 fontsize=10, color=TEXT, loc="left")
    ax.set_xlabel("distance between the window and the reference (higher = more different)", fontsize=9,
                  color=MUTED)
    return fig


def studies(runs: pd.DataFrame) -> Figure | None:
    study_runs = runs[runs["experiment"] == "winterload/studies"].drop_duplicates("tags.mlflow.runName", keep="last")
    if study_runs.empty:
        return None
    study_runs = study_runs.assign(variant=study_runs["tags.mlflow.runName"].str.split(": ", n=1).str[1]
                                   .replace({"baseline": "seasonal naive (no model)"}))
    fig = Figure(figsize=(12, 6.4), layout="constrained")
    axes = fig.subplots(2, 3)
    for ax, (study, chosen) in zip(axes.flat, CHOSEN.items(), strict=False):
        rows = study_runs[study_runs["params.study"] == study].sort_values("metrics.mean_mape", ascending=False)
        colors = [BLUE if variant == chosen else GRAY for variant in rows["variant"]]
        ax.barh(rows["variant"], rows["metrics.mean_mape"], color=colors, height=0.6)
        for y, value in enumerate(rows["metrics.mean_mape"]):
            ax.text(value, y, f" {value:.2%}", va="center", fontsize=8, color=TEXT)
        ax.set_title(study, fontsize=10, color=TEXT, loc="left")
        _style(ax, percent=False)
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x", color=GRID, linewidth=0.6)
        ax.xaxis.set_major_formatter(PERCENT)
        ax.tick_params(axis="y", labelsize=8)
        ax.margins(x=0.25)
    ax = axes[1][1]
    seasons = study_runs[study_runs["params.study"] == "seasonal_models"]
    x = np.arange(len(seasons))
    ax.bar(x - 0.2, seasons["metrics.single_mape"], width=0.37, color=BLUE, label="one model for all seasons (kept)")
    ax.bar(x + 0.2, seasons["metrics.seasonal_mape"], width=0.37, color=ORANGE, label="one model per season")
    ax.set_xticks(x, seasons["params.season"].tolist())
    ax.set_title("seasonal_models", fontsize=10, color=TEXT, loc="left")
    ax.legend(fontsize=8, frameon=False, loc="lower center", bbox_to_anchor=(0.5, -0.38))
    _style(ax)
    axes[1][2].axis("off")
    axes[1][2].legend([Patch(color=BLUE), Patch(color=GRAY)], ["the variant the model uses", "the alternatives"],
                      fontsize=9, frameon=False, loc="center")
    fig.suptitle("Feature study (notebooks/training/feature_study.ipynb): mean MAPE over six 8-week folds, lower is "
                 "better", fontsize=11, color=TEXT, x=0.01, ha="left")
    return fig


def final_test(runs: pd.DataFrame) -> Figure | None:
    tested = _top(runs, "final_test").dropna(subset=["metrics.test_mape"])
    if tested.empty:
        return None
    run = tested.iloc[-1]
    fig = Figure(figsize=(8, 2.4), layout="constrained")
    ax = fig.subplots()
    bars = [("seasonal-naive baseline", run["metrics.baseline_test_mape"], GRAY),
            ("tuned model", run["metrics.test_mape"], BLUE)]
    for y, (label, value, color) in enumerate(bars):
        ax.barh(y, value, color=color, height=0.55)
        ax.text(value, y, f" {value:.2%}", va="center", fontsize=9, color=TEXT)
    ax.axvline(run["metrics.target_test_mape"], color=TEXT, linewidth=1.2)
    ax.text(run["metrics.target_test_mape"], 1.45, f"target {run['metrics.target_test_mape']:.2%}", fontsize=8,
            color=TEXT, ha="center")
    ax.set_yticks(range(len(bars)), [label for label, _, _ in bars], fontsize=9)
    ax.set_ylim(-0.5, 1.7)
    ax.xaxis.set_major_formatter(PERCENT)
    _style(ax, percent=False)
    ax.grid(axis="y", visible=False)
    ax.set_title(f"Final test on the held-out year ({int(float(run['params.test_rows']))} hours), read once",
                 fontsize=10, color=TEXT, loc="left")
    return fig


def schedule(executions: pd.DataFrame, missing: pd.DataFrame) -> Figure | None:
    scheduled = executions[executions["trigger"] != "manual"].sort_values("started_at")
    if scheduled.empty:
        return None
    last = scheduled.drop_duplicates(["flow", "scheduled_date"], keep="last")
    flows = sorted(set(scheduled["flow"]) | set(missing.get("flow", [])))
    fig = Figure(figsize=(11, 0.9 + 0.45 * len(flows)), layout="constrained")
    ax = fig.subplots()
    for state, rows in last.groupby("state"):
        ax.scatter(pd.to_datetime(rows["scheduled_date"]), rows["flow"].map(flows.index), marker="s", s=60,
                   color=STATUS.get(state, GRAY), label=f"{state} (last attempt)")
    if len(missing):
        ax.scatter(pd.to_datetime(missing["scheduled_date"]), missing["flow"].map(flows.index), marker="s", s=60,
                   facecolors="white", edgecolors=TEXT, label="no run (missing_runs.csv)")
    ax.set_yticks(range(len(flows)), flows, fontsize=9)
    ax.set_ylim(len(flows) - 0.5, -0.5)
    _dates(ax, pd.to_datetime(scheduled["scheduled_date"]))
    _style(ax, percent=False)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    ax.legend(fontsize=8, frameon=False, ncols=4, loc="lower left", bbox_to_anchor=(0, 1.0))
    ax.set_title("Triggered (not manual) Kestra runs on atc.darker.dev (docs/runs/executions.csv)", fontsize=10,
                 color=TEXT, loc="left", pad=24)
    return fig


def forecast_coverage(outputs: pd.DataFrame) -> Figure | None:
    if outputs.empty:
        return None
    days = pd.to_datetime(outputs["date"])
    rows = [("realised load", "energy_load_hours")] + [(f"{role} forecast", f"forecasts_{role}")
                                                        for role in ("champion", "challenger", "baseline")]
    fig = Figure(figsize=(11, 1.2 + 0.45 * len(rows)), layout="constrained")
    ax = fig.subplots()
    for y, (_, column) in enumerate(rows):
        hours = outputs[column].astype(int)
        # A Zurich day has 23 to 25 hours; the load counts UTC days of 24.
        full, partial, none = hours >= 23, (hours > 0) & (hours < 23), hours == 0
        ax.scatter(days[full], [y] * full.sum(), marker="s", s=60, color=BLUE,
                   label="all hours of the day" if y == 0 else None)
        ax.scatter(days[partial], [y] * partial.sum(), marker="s", s=60, facecolors="white", edgecolors=BLUE,
                   linewidths=1.5, label="some hours (number above)" if y == 0 else None)
        for day, count in zip(days[partial], hours[partial], strict=True):
            ax.annotate(str(count), (day, y), xytext=(0, 7), textcoords="offset points", ha="center", fontsize=7,
                        color=TEXT)
        ax.scatter(days[none], [y] * none.sum(), marker="s", s=60, facecolors="white", edgecolors=GRAY,
                   linewidths=0.8, label="nothing stored" if y == 0 else None)
    ax.set_yticks(range(len(rows)), [label for label, _ in rows], fontsize=9)
    ax.set_ylim(len(rows) - 0.5, -0.7)
    _style(ax, percent=False)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    _dates(ax, days)
    ax.legend(fontsize=8, frameon=False, ncols=3, loc="lower left", bbox_to_anchor=(0, 1.0))
    ax.set_title("What the scheduled runs left in the store, per day (docs/runs/outputs.csv)", fontsize=10,
                 color=TEXT, loc="left", pad=24)
    return fig


def render(runs: pd.DataFrame, executions: pd.DataFrame, missing: pd.DataFrame, outputs: pd.DataFrame,
           out_dir: Path) -> list[Path]:
    charts: dict[str, Callable[[], Figure | None]] = {
        "schedule": lambda: schedule(executions, missing),
        "forecast_coverage": lambda: forecast_coverage(outputs),
    }
    if not runs.empty:
        charts |= {"tuning_trials": lambda: tuning_trials(runs), "tuning_folds": lambda: tuning_folds(runs),
                   "tuning_params": lambda: tuning_params(runs), "validation_gate": lambda: validation_gate(runs),
                   "champion_challenger": lambda: champion_challenger(runs), "monitoring": lambda: monitoring(runs),
                   "drift_columns": lambda: drift_columns(runs), "studies": lambda: studies(runs),
                   "final_test": lambda: final_test(runs)}
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name, draw in charts.items():
        try:
            fig = draw()
        except KeyError as error:
            # A metric the chart needs was never logged by the runs exported so far.
            logger.info("CHARTS: skipped %s, the runs have no %s yet", name, error)
            continue
        if fig is None:
            logger.info("CHARTS: skipped %s, no runs for it yet", name)
            continue
        path = out_dir / f"{name}.png"
        fig.savefig(path, dpi=150, facecolor="white")
        written.append(path)
    logger.info("CHARTS: wrote %s chart(s) to %s", len(written), out_dir)
    return written


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    evidence = evidence_repository()
    render(evidence.read("mlflow_runs"), evidence.read("executions"), evidence.read("missing_runs"),
           evidence.read("outputs"), OUT_DIR)


if __name__ == "__main__":
    main()
