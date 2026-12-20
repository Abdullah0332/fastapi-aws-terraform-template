"""FastAPI service: health check, version, and one example endpoint."""

import logging
import time
from dataclasses import asdict
from typing import Annotated

from fastapi import FastAPI, Request
from pydantic import BaseModel, Field

from app.config import Settings
from app.logging_config import configure_logging
from app.stats import summarize

logger = logging.getLogger("app.request")

HEALTH_PATH = "/health"
MAX_VALUES = 10_000
# Keeps sums and squares finite: an infinite mean or stdev cannot be written as JSON.
MAX_MAGNITUDE = 1e15

Value = Annotated[float, Field(ge=-MAX_MAGNITUDE, le=MAX_MAGNITUDE, allow_inf_nan=False)]


class SummaryRequest(BaseModel):
    values: list[Value] = Field(min_length=1, max_length=MAX_VALUES)


class SummaryResponse(BaseModel):
    count: int
    mean: float
    median: float
    minimum: float
    maximum: float
    stdev: float | None


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    configure_logging(settings.log_level)

    app = FastAPI(title="fastapi-aws-terraform-template", version=settings.version)

    @app.middleware("http")
    async def log_request(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        # The load balancer polls this path every few seconds; logging it only adds CloudWatch cost.
        if request.url.path != HEALTH_PATH:
            logger.info(
                "request",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration_ms": round((time.perf_counter() - start) * 1000, 2),
                },
            )
        return response

    @app.get(HEALTH_PATH)
    def health() -> dict[str, str]:
        """Target of the load balancer health check. Must stay cheap."""
        return {"status": "ok"}

    @app.get("/version")
    def version() -> dict[str, str]:
        """Which build is running. The deploy pipeline checks this after a release."""
        return {"version": settings.version, "environment": settings.environment}

    @app.post("/v1/summary", response_model=SummaryResponse)
    def summary(body: SummaryRequest) -> SummaryResponse:
        """Example endpoint: summary statistics for a list of numbers."""
        return SummaryResponse(**asdict(summarize(body.values)))

    return app


app = create_app()
