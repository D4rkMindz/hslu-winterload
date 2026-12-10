import dataclasses
import datetime as dt

import pytest


def forecast(env, **params):
    response = env.client.get("/api/forecast", params=params)
    assert response.status_code == 200
    return response.json()


def test_temperature_offset_is_exact(env):
    base, warm = forecast(env), forecast(env, temp_offset=-2.5)
    for a, b in zip(base["hours"], warm["hours"], strict=True):
        if a["inputs"]["temperature_2m"] is not None:
            assert b["inputs"]["temperature_2m"] == pytest.approx(a["inputs"]["temperature_2m"] - 2.5)
    assert warm["what_if"]["temp_offset"] == -2.5


def test_cloud_clips_at_100_and_radiation_zero(env):
    body = forecast(env, cloud_scale=200, radiation_scale=0)
    assert {h["inputs"]["cloud_cover"] for h in body["hours"]} == {100.0}  # stored 60 * 2 = 120 -> 100
    assert {h["inputs"]["shortwave_radiation"] for h in body["hours"]} == {0.0}


@pytest.mark.parametrize(("holiday", "value"), [("none", 0.0), ("full", 1.0)])
def test_holiday_override(env, holiday, value):
    body = forecast(env, holiday=holiday)
    assert {h["inputs"]["holiday_share_ch"] for h in body["hours"]} == {value}


def test_baseline_and_actual_stay_as_stored(env):
    base = forecast(env)
    changed = forecast(env, temp_offset=5, cloud_scale=0, radiation_scale=200, holiday="full")
    assert [h["baseline"] for h in base["hours"]] == [h["baseline"] for h in changed["hours"]]
    assert [h["actual"] for h in base["hours"]] == [h["actual"] for h in changed["hours"]]
    assert [h["champion"] for h in base["hours"]] != [h["champion"] for h in changed["hours"]]


def test_skipped_hours_list_the_missing_input(env):
    hours = forecast(env)["hours"]
    assert hours[0]["skipped"] and hours[0]["missing"] == ["temperature_2m"]
    assert hours[0]["champion"] is None and hours[0]["contributions"] is None
    assert hours[0]["baseline"] is not None
    assert not any(h["skipped"] or h["missing"] for h in hours[1:])


def test_contributions_sum_to_the_prediction(env):
    body = forecast(env, temp_offset=3)
    for hour in body["hours"][1:]:
        total = sum(hour["contributions"].values()) + body["expected_value"]
        assert total == pytest.approx(hour["champion"], abs=1e-6)


def test_contributions_off_gives_null(env):
    body = forecast(env, contributions="false")
    assert all(h["contributions"] is None for h in body["hours"])
    assert body["expected_value"] is None
    assert body["hours"][1]["champion"] is not None


def test_in_sample_flag(env):
    assert forecast(env, day="2026-10-05")["in_sample"] is True  # training_end 2026-11-01
    assert forecast(env)["in_sample"] is False
    env.champion.info = dataclasses.replace(env.champion.info, training_end=dt.date(2026, 12, 10))
    env.clock(61)  # the registry is asked again after a minute
    on_end = forecast(env)
    assert on_end["in_sample"] is False and on_end["training_end"] == "2026-12-10"  # exclusive end


def test_training_end_source_falls_back_to_created_at(env):
    env.champion.info = dataclasses.replace(env.champion.info, training_end_source="created_at")
    body = forecast(env)
    assert body["training_end_source"] == "created_at"
    assert env.client.get("/api/model").json()["tags"]["training_end_source"] == "created_at"


def test_no_training_end_is_not_in_sample(env):
    env.champion.info = dataclasses.replace(env.champion.info, training_end=None, training_end_source=None)
    body = forecast(env, day="2026-10-05")
    assert body["in_sample"] is False and body["training_end"] is None and body["training_end_source"] is None
