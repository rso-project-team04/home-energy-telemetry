import os
from fastapi import FastAPI
from adapters.memory import InMemoryEventRepository
from domain.ports import EventRepository
from web.api import create_router


def build_repository() -> EventRepository:
    dsn = os.getenv("DATABASE_URL")
    if dsn:
        from adapters.postgres import PostgresEventRepository

        repository = PostgresEventRepository(dsn)
        repository.ensure_schema()
        return repository
    return InMemoryEventRepository()


def create_app() -> FastAPI:
    repository = build_repository()
    app = FastAPI(title="Telemetry service")
    app.include_router(create_router(readiness_checks={"db": repository.is_available}))
    return app


app = create_app()
