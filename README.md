# anomaly-detector

Tells you whether a reading is abnormal. It keeps no state and works with any numeric series and any forecaster.

| Mode | Compares the reading with |
|---|---|
| `forecast-residual` | A forecast that was issued before the reading |
| `robust-mad` | The median and spread of recent history |

A reading is `suspect` when it is out of range, and `confirmed` when at least `k` of the last `n` readings were too high.

## Run

```
uv sync && uv run uvicorn anomaly_detector.app:app --port 8080
```

Or `docker build -t anomaly-detector .`.

## Use

```
curl localhost:8080/v1/detect -H 'content-type: application/json' -d '{
  "mode": "forecast-residual", "series_id": "node-1.cpu", "unit": "%", "at": "2026-01-15T10:30:00Z", "observed": 90,
  "reference": {"forecast_id": "f-1", "issued_at": "2026-01-15T10:29:00Z", "target_at": "2026-01-15T10:30:00Z",
                "p10": 10, "p50": 20, "p90": 30},
  "previous_high": [true, true], "rule": {"delta": 10, "epsilon": 2, "k": 2, "n": 3}}'
```

The answer has the `status`, the `threshold` that was applied and a `score`. Your application keeps the previous flags and sends them as `previous_high`.

| Endpoint | Use |
|---|---|
| `POST /v1/detect` | Judge one reading |
| `GET /healthz`, `GET /readyz`, `GET /version` | Liveness, readiness, version |
| `GET /docs` | Interactive documentation |
The full contract is in [openapi.json](openapi.json).

## Test

```
uv sync && uv run pytest
```

The service has no authentication: keep it on a private network.

## Related repositories

| Repository | How it relates |
|---|---|
| [forecast-service](https://github.com/dannydenovi/forecast-service) | Produces the forecasts that `forecast-residual` mode compares with |
| [TEMA-Offloading](https://github.com/dannydenovi/TEMA-Offloading) | Uses both services to move a wildfire detector away from overloaded machines |

This service needs neither of them and works on its own.
