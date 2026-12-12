import os
import uuid
from datetime import datetime, timezone
import pytest
from domain.entities import Measurement, StateChange

DSN = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DSN, reason="TEST_DATABASE_URL not set")

T = datetime(2026, 12, 1, 18, 0, tzinfo=timezone.utc)


@pytest.fixture
def repo():
    from adapters.postgres import PostgresEventRepository

    r = PostgresEventRepository(DSN)
    r.ensure_schema()
    yield r
    r.close()


def test_numeric_measurement_is_stored_once(repo):
    m = Measurement(str(uuid.uuid4()), "grelnik-1", "power", 1850, "W", T)
    assert repo.add_measurement(m) is True
    assert repo.add_measurement(m) is False


def test_boolean_measurement_is_stored(repo):
    m = Measurement(str(uuid.uuid4()), "okno-dnevna", "contact", True, None, T)
    assert repo.add_measurement(m) is True


def test_state_change_is_stored_once(repo):
    s = StateChange(str(uuid.uuid4()), "grelnik-1", "on", False, None, "automation", T)
    assert repo.add_state_change(s) is True
    assert repo.add_state_change(s) is False


def test_is_available(repo):
    assert repo.is_available()
