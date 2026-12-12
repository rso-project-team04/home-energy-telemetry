from pathlib import Path
from psycopg_pool import ConnectionPool
from domain.entities import Measurement, StateChange, Value
from domain.ports import EventRepository

SCHEMA = Path(__file__).with_name("schema.sql")


def _split(value: Value) -> tuple[float | None, bool | None]:
    # bool first, True is also an int
    #domain already checked that its int/bool
    if isinstance(value, bool):
        return None, value
    return float(value), None


class PostgresEventRepository(EventRepository):
    def __init__(self, dsn: str):
        self._pool = ConnectionPool(dsn, min_size=1, max_size=5, timeout=5, open=True) #so we dont open connection for every measurement

    def ensure_schema(self) -> None:
        with self._pool.connection() as conn:
            conn.execute(SCHEMA.read_text())

    def add_measurement(self, measurement: Measurement) -> bool:
        num, flag = _split(measurement.value)
        with self._pool.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO measurements
                    (event_id, device_id, metric, num_value, bool_value, unit, measured_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (event_id) DO NOTHING
                """,
                (measurement.event_id, measurement.device_id, measurement.metric,
                 num, flag, measurement.unit, measurement.measured_at),
            )
            return cur.rowcount == 1

    def add_state_change(self, change: StateChange) -> bool:
        num, flag = _split(change.value)
        with self._pool.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO state_changes
                    (event_id, device_id, attribute, num_value, bool_value, unit, trigger, occurred_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (event_id) DO NOTHING
                """,
                (change.event_id, change.device_id, change.attribute,
                 num, flag, change.unit, change.trigger, change.occurred_at),
            )
            return cur.rowcount == 1

    def is_available(self) -> bool:
        try:
            with self._pool.connection(timeout=2) as conn:
                conn.execute("SELECT 1")
            return True
        except Exception:
            return False

    def close(self) -> None:
        self._pool.close()
