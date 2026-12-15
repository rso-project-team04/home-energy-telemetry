import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from adapters.memory import InMemoryEventRepository
from domain.ports import EventRepository
from usecases.get_energy import GetEnergy
from usecases.get_measurement_series import GetMeasurementSeries
from usecases.get_state_series import GetStateSeries
from usecases.record_event import RecordEvent
from web.api import create_router
from web.energy import create_energy_router
from web.problems import add_problem_handlers
from web.series import create_series_router


logging.basicConfig(level=logging.INFO)


def build_repository() -> EventRepository:
   dsn = os.getenv("DATABASE_URL")
   if dsn:
       from adapters.postgres import PostgresEventRepository

       repository = PostgresEventRepository(dsn)
       repository.ensure_schema()
       return repository
   return InMemoryEventRepository()


def create_app(repository: EventRepository | None = None) -> FastAPI:
   # tests pass their own repository
   repository = repository or build_repository()
   record = RecordEvent(repository)

   consumer = None
   nats_url = os.getenv("NATS_URL")
   if nats_url:
       from adapters.nats_consumer import NatsConsumer

       consumer = NatsConsumer(nats_url, record)

   @asynccontextmanager
   async def lifespan(app: FastAPI):
       if consumer:
           await consumer.start()
       yield
       if consumer:
           await consumer.stop()
       if hasattr(repository, "close"):
           repository.close()

   checks = {"db": repository.is_available}
   if consumer:
       checks["nats"] = consumer.is_connected

   app = FastAPI(title="Telemetry service", lifespan=lifespan)
   add_problem_handlers(app)
   app.include_router(create_router(readiness_checks=checks))
   app.include_router(create_series_router(GetMeasurementSeries(repository), GetStateSeries(repository)))
   app.include_router(create_energy_router(GetEnergy(repository)))
   return app


app = create_app()
