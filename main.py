from fastapi import FastAPI
from web.api import create_router

def create_app() -> FastAPI:
    app = FastAPI(title="Telemetry service")
    app.include_router(create_router(readiness_checks={}))
    return app

app = create_app()
