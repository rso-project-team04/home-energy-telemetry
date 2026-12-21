from datetime import datetime
from fastapi import APIRouter
from pydantic import BaseModel
from usecases.get_energy import GetEnergy
from web.series import PointOut


class DeviceEnergyOut(BaseModel):
    deviceId: str  # camelCase, as in the contract
    points: list[PointOut]


class EnergyOut(BaseModel):
    unit: str
    devices: list[DeviceEnergyOut]


def create_energy_router(get_energy: GetEnergy) -> APIRouter:
    router = APIRouter(prefix="/api/telemetry")

    @router.get("/energy", response_model=EnergyOut)
    def energy(start: datetime, end: datetime, interval: str):
        per_device = get_energy(start, end, interval)
        return EnergyOut(
            unit="kWh",
            # sorted, so the order doesn't depend on which repository is used
            devices=[
                DeviceEnergyOut(
                    deviceId=device_id,
                    points=[PointOut(t=p.t, value=p.value) for p in points],
                )
                for device_id, points in sorted(per_device.items())
            ],
        )

    return router
