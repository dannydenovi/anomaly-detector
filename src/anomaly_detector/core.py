"""Robust, stateless anomaly rules. Knows nothing about Kubernetes, forecasters or experiments."""
from __future__ import annotations

import statistics

from .contracts import DetectRequest, DetectResponse
from .service import ApiError

RESIDUAL_REVISION = "residual-1"
MAD_REVISION = "robust-mad-1"


def detect(req: DetectRequest) -> DetectResponse:
    rule = req.rule
    if req.mode == "forecast-residual":
        ref = req.reference
        assert ref is not None
        if ref.target_at != req.at:
            raise ApiError(422, "TARGET_MISMATCH", "Reference forecast is for a different timestamp")
        if ref.issued_at >= req.at:
            raise ApiError(422, "LOOKAHEAD", "Reference forecast was not available before the observation")
        upper, lower = ref.p90 + rule.delta, ref.p10 - rule.delta
        score = (req.observed - ref.p50) / max(ref.p90 - ref.p50, rule.epsilon)
        revision, prefix = RESIDUAL_REVISION, "UPPER_BAND"
    else:
        past = req.history or []
        if len(past) < rule.min_samples:
            raise ApiError(422, "HISTORY_TOO_SHORT", f"robust-mad needs at least {rule.min_samples} past samples")
        median = statistics.median(past)
        spread = max(1.4826 * statistics.median(abs(v - median) for v in past), rule.epsilon)
        upper, lower = median + rule.mad_threshold * spread, median - rule.mad_threshold * spread
        score = (req.observed - median) / spread
        revision, prefix = MAD_REVISION, "ROBUST_DEVIATION"

    high, low = req.observed > upper, req.observed < lower
    previous = req.previous_high[-(rule.n - 1):] if rule.n > 1 else []
    count = sum(previous) + high
    complete = len(previous) == rule.n - 1
    if high and count >= rule.k and complete:
        status, reason = "confirmed", f"{prefix}_PERSISTENT"
    elif high:
        status, reason = "suspect", f"{prefix}_EXCEEDED" if complete else "WINDOW_INCOMPLETE"
    elif low:
        status, reason = "suspect", "BELOW_EXPECTED_RANGE"
    else:
        status, reason = "normal", "WITHIN_RANGE"
    return DetectResponse.model_validate({
        "status": status, "direction": "high" if high else "low" if low else "none",
        "threshold": round(upper, 4), "excess": round(req.observed - upper, 4), "score": round(score, 4),
        "high_count": count, "window": len(previous) + 1, "reason_code": reason, "detector_revision": revision})
