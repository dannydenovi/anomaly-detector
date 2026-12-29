import pytest
from fastapi.testclient import TestClient

from anomaly_detector.app import app

BASE = {"mode": "forecast-residual", "series_id": "node-1.cpu", "unit": "%", "at": "2026-01-15T10:30:00Z", "observed": 90,
        "reference": {"forecast_id": "f-1", "issued_at": "2026-01-15T10:29:00Z", "target_at": "2026-01-15T10:30:00Z",
                      "p10": 10, "p50": 20, "p90": 30},
        "previous_high": [True, True], "rule": {"delta": 10, "epsilon": 2, "k": 2, "n": 3}}


def post(**kw):
    return TestClient(app).post("/v1/detect", json={**BASE, **kw})


def test_persistent_excess_is_confirmed():
    r = post().json()
    assert (r["status"], r["direction"], r["threshold"], r["high_count"]) == ("confirmed", "high", 40, 3)


@pytest.mark.parametrize(("change", "status"), [
    ({"previous_high": [False, False]}, "suspect"), ({"previous_high": []}, "suspect"),
    ({"observed": 40}, "normal"), ({"observed": 25}, "normal"), ({"observed": -5}, "suspect")])
def test_other_readings(change, status):
    assert post(**change).json()["status"] == status


def test_look_ahead_and_wrong_time_are_refused():
    ref = BASE["reference"]
    assert post(reference={**ref, "issued_at": BASE["at"]}).json()["code"] == "LOOKAHEAD"
    assert post(reference={**ref, "target_at": "2026-01-15T10:31:00Z"}).json()["code"] == "TARGET_MISMATCH"


def test_robust_mode_needs_no_forecast():
    kw = {"mode": "robust-mad", "reference": None, "history": [20.0] * 40}
    assert post(**kw).json()["status"] == "confirmed"
    assert post(**kw, observed=20).json()["score"] == 0
    assert post(**{**kw, "history": [20.0] * 3}).json()["code"] == "HISTORY_TOO_SHORT"
