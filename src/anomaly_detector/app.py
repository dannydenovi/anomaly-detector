from __future__ import annotations

import os

from .contracts import DetectRequest, DetectResponse, ErrorBody
from .core import MAD_REVISION, RESIDUAL_REVISION, detect
from .service import create_app

app = create_app("anomaly-detector", "1.0.0", max_inflight=int(os.environ.get("MAX_INFLIGHT", "16")),
                 ready=lambda: {"detectors": [RESIDUAL_REVISION, MAD_REVISION]})


@app.post("/v1/detect", response_model=DetectResponse, responses={c: {"model": ErrorBody} for c in (422, 429)})
def post_detect(req: DetectRequest) -> DetectResponse:
    return detect(req)
