from datetime import datetime
from fastapi import APIRouter
from pydantic import BaseModel
from usecases.get_measurement_series import GetMeasurementSeries


class PointOut(BaseModel):
    t: datetime
    value: float | bool


class SeriesOut(BaseModel):
    unit: str | None
    points: list[PointOut]


def create_series_router(get_series: GetMeasurementSeries) -> APIRouter:
    router = APIRouter(prefix="/api/telemetry")

    @router.get("/devices/{device_id}/metrics/{metric}", response_model=SeriesOut)
    def measurement_series(
        device_id: str, metric: str, start: datetime, end: datetime, interval: str
    ):
        series = get_series(device_id, metric, start, end, interval)
        return SeriesOut(
            unit=series.unit,
            points=[PointOut(t=p.t, value=p.value) for p in series.points],
        )

    return router
