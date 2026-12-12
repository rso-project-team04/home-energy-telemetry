from fastapi import FastAPI
from fastapi.testclient import TestClient

from web.api import create_router


def client(checks):
    app = FastAPI()
    app.include_router(create_router(checks))
    return TestClient(app)


def test_live_is_always_ok():
    assert client({}).get("/health/live").status_code == 200


def test_ready_when_all_checks_pass():
    assert client({"nats": lambda: True}).get("/health/ready").status_code == 200


def test_not_ready_when_a_check_fails():
    r = client({"nats": lambda: True, "db": lambda: False}).get("/health/ready")
    assert r.status_code == 503
    assert r.json()["checks"]["db"] is False
