"""Wire contracts. Versioned with the service; every timestamp is timezone-aware UTC."""
from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, PlainSerializer, model_validator

from .timeutil import iso, parse

UTCTime = Annotated[datetime, AfterValidator(parse), PlainSerializer(iso, return_type=str)]
Finite = Annotated[float, Field(allow_inf_nan=False)]
Unit = Annotated[str, Field(min_length=1, max_length=16)]
Id = Annotated[str, Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:\-]+$")]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class ErrorBody(Contract):
    code: str
    message: str
    retryable: bool = False
    trace_id: str


class Reference(Contract):
    forecast_id: Id
    issued_at: UTCTime
    target_at: UTCTime
    p10: Finite
    p50: Finite
    p90: Finite

    @model_validator(mode="after")
    def _ordered(self) -> Reference:
        if not self.p10 <= self.p50 <= self.p90:
            raise ValueError("quantiles are crossed")
        return self


class DetectRule(Contract):
    delta: float = Field(80, ge=0, allow_inf_nan=False)
    epsilon: float = Field(10, gt=0, allow_inf_nan=False)
    k: int = Field(3, ge=1, le=60)
    n: int = Field(4, ge=1, le=60)
    mad_threshold: float = Field(3.5, gt=0, le=100)
    min_samples: int = Field(20, ge=3, le=4096)

    @model_validator(mode="after")
    def _kn(self) -> DetectRule:
        if self.k > self.n:
            raise ValueError("k cannot exceed n")
        return self


class DetectRequest(Contract):
    mode: Literal["forecast-residual", "robust-mad"]
    series_id: Id
    unit: Unit
    at: UTCTime
    observed: Finite
    reference: Reference | None = None
    history: list[Finite] | None = Field(None, max_length=4096)
    previous_high: list[bool] = Field(default_factory=list, max_length=59)
    rule: DetectRule = Field(default_factory=lambda: DetectRule())

    @model_validator(mode="after")
    def _inputs(self) -> DetectRequest:
        if self.mode == "forecast-residual" and self.reference is None:
            raise ValueError("forecast-residual needs a reference forecast")
        if self.mode == "robust-mad" and self.history is None:
            raise ValueError("robust-mad needs history that excludes the current point")
        return self


class DetectResponse(Contract):
    status: Literal["normal", "suspect", "confirmed"]
    direction: Literal["high", "low", "none"]
    threshold: float
    excess: float
    score: Finite
    high_count: int
    window: int
    reason_code: str
    detector_revision: str


# --- pipeline ----------------------------------------------------------------------------------
