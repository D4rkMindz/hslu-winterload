import datetime as dt

from winterload.forecast.evaluation.splits import TEST_END, TEST_START, TRAIN_START
from winterload.forecast.lifecycle.retrain_trigger import (
    DRIFT_SHARE_THRESHOLD,
    SAME_WEEKS_LAST_YEAR,
    SAME_WEEKS_TRAINING_YEARS,
    SEASON,
    DriftTriggerPolicy,
    drift_reference,
)

START, END = dt.date(2026, 11, 5), dt.date(2026, 11, 12)


def test_half_of_the_columns_drifting_triggers_a_retrain():
    assert DRIFT_SHARE_THRESHOLD == 0.5
    assert DriftTriggerPolicy().decide(0.5).retrain
    assert not DriftTriggerPolicy().decide(0.49).retrain


def test_before_the_final_test_the_reference_is_the_same_weeks_of_the_champions_training_years():
    reference = drift_reference(START, END, test_year_released=False, champion_training_end=dt.date(2026, 9, 30))

    assert reference.kind == SAME_WEEKS_TRAINING_YEARS
    # November 2025 lies in the test year, which stays out like out of the champion's training data.
    assert [start.year for start, _ in reference.windows] == [2024, 2023, 2022]
    for start, end in reference.windows:
        same_week = start + SEASON
        assert (same_week.weekday(), same_week.month) == (START.weekday(), START.month)
        assert end - start == END - START + 2 * SEASON
        assert TRAIN_START <= start and end <= TEST_START


def test_the_reference_holds_only_weeks_the_champion_trained_on():
    # 52 weeks before a window in autumn 2027 lie after TEST_END, but after this champion's training end.
    start = dt.date(2027, 11, 4)
    reference = drift_reference(start, start + dt.timedelta(days=7), test_year_released=False,
                                champion_training_end=dt.date(2026, 10, 1))

    assert reference.windows
    assert all(end <= TEST_START or start >= TEST_END for start, end in reference.windows)
    assert all(end <= dt.date(2026, 10, 1) for _, end in reference.windows)


def test_without_a_champion_and_before_the_final_test_there_is_no_reference():
    assert drift_reference(START, END, test_year_released=False, champion_training_end=None) is None


def test_after_the_final_test_the_reference_is_the_same_weeks_a_year_earlier():
    reference = drift_reference(START, END, test_year_released=True, champion_training_end=None)

    assert reference.kind == SAME_WEEKS_LAST_YEAR
    [(start, end)] = reference.windows
    assert (start + SEASON, end - SEASON) == (START - dt.timedelta(weeks=52), END - dt.timedelta(weeks=52))
