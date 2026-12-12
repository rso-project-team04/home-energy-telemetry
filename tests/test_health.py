from fastapi import FastAPI
from fastapi.testclient import TestClient

from web.api import create_router


def client(checks):
    app = FastAPI()
    app.include_router(create_router(checks))
    return TestClient(app)


def test_live_je_vedno_ok():
    assert client({}).get("/health/live").status_code == 200


def test_ready_ok_ko_vse_deluje():
    assert client({"nats": lambda: True}).get("/health/ready").status_code == 200


def test_ready_503_ko_odvisnost_ne_dela():
    r = client({"nats": lambda: True, "db": lambda: False}).get("/health/ready")
    assert r.status_code == 503
    assert r.json()["checks"]["db"] is False
