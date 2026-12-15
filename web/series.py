from datetime import datetime
from fastapi import APIRouter
from pydantic import BaseModel
from domain.series import Series
from usecases.get_measurement_series import GetMeasurementSeries
from usecases.get_state_series import GetStateSeries

class PointOut(BaseModel):
    t: datetime
    value: float | bool


class SeriesOut(BaseModel):
    unit: str | None
    points: list[PointOut]


def _out(series: Series) -> SeriesOut:
    """converts Series for API"""
    return SeriesOut(
        unit=series.unit,
        points=[PointOut(t=p.t, value=p.value) for p in series.points],
    )


def create_series_router(get_series: GetMeasurementSeries,
                         get_state_series: GetStateSeries) -> APIRouter:
    router = APIRouter(prefix="/api/telemetry")

    @router.get("/devices/{device_id}/metrics/{metric}", response_model=SeriesOut)
    def measurement_series(
        device_id: str, metric: str, start: datetime, end: datetime,
        interval: str | None = None, #can be none
    ):
        return _out(get_series(device_id, metric, start, end, interval))

    @router.get("/devices/{device_id}/state/{attribute}", response_model=SeriesOut)
    def state_series(device_id: str, attribute: str, start: datetime, end: datetime):
        return _out(get_state_series(device_id, attribute, start, end)) #returns steps of state changes, no interval

    return router
