from typing import Callable
from fastapi import APIRouter, Response

Check = Callable[[], bool] #vrne True če je odvisnost dosegljiva


def create_router(readiness_checks: dict[str, Check]) -> APIRouter:
    router = APIRouter()

    @router.get("/health/live")
    def live():
        return {"status": "ok"}

    @router.get("/health/ready")
    def ready(response: Response):
        results = {name: check() for name, check in readiness_checks.items()} # npr {"nats": …, "db": …}
        ok = all(results.values())
        if not ok:
            response.status_code = 503
        return {"status": "ok" if ok else "unavailable", "checks": results}

    return router
