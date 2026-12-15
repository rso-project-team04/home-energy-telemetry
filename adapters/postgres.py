from datetime import datetime, timedelta
from pathlib import Path
from psycopg_pool import ConnectionPool
from domain.entities import Measurement, StateChange, Value
from domain.ports import EventRepository
from domain.series import Point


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

    def latest_measurement(self, device_id: str, metric: str,
                           before: datetime) -> Measurement | None:
        """gets the newest measurement of the station and metric and creates Measurement"""
        with self._pool.connection() as conn:
            row = conn.execute(
                """
                SELECT event_id, num_value, bool_value, unit, measured_at
                FROM measurements
                WHERE device_id = %s AND metric = %s AND measured_at < %s
                ORDER BY measured_at DESC
                LIMIT 1
                """,
                (device_id, metric, before),
            ).fetchone()
        if row is None:
            return None
        event_id, num, flag, unit, measured_at = row
        value = flag if flag is not None else num
        return Measurement(event_id, device_id, metric, value, unit, measured_at)

    def measurement_averages(self, device_id: str, metric: str, start: datetime,
                             end: datetime, step: timedelta) -> list[Point]:
        """base calculates the average from points in intervals"""
        with self._pool.connection() as conn:
            rows = conn.execute(
                """
                SELECT date_bin(%s, measured_at, %s) AS bucket, avg(num_value)
                FROM measurements
                WHERE device_id = %s AND metric = %s
                  AND measured_at >= %s AND measured_at < %s
                  AND num_value IS NOT NULL
                GROUP BY bucket
                ORDER BY bucket
                """,
                (step, start, device_id, metric, start, end),
            ).fetchall()
        return [Point(t, value) for t, value in rows]

    def measurement_points(self, device_id: str, metric: str, start: datetime,
                           end: datetime) -> list[Point]:
        """same query as averages, but without bins and averages"""
        with self._pool.connection() as conn:
            rows = conn.execute(
                """
                SELECT measured_at, num_value, bool_value
                FROM measurements
                WHERE device_id = %s AND metric = %s
                  AND measured_at >= %s AND measured_at < %s
                ORDER BY measured_at
                """,
                (device_id, metric, start, end),
            ).fetchall()
        return [Point(t, flag if flag is not None else num) for t, num, flag in rows]

    def latest_state_change(self, device_id: str, attribute: str,
                            before: datetime) -> StateChange | None:
        with self._pool.connection() as conn:
            row = conn.execute(
                """
                SELECT event_id, num_value, bool_value, unit, trigger, occurred_at
                FROM state_changes
                WHERE device_id = %s AND attribute = %s AND occurred_at < %s
                ORDER BY occurred_at DESC
                LIMIT 1
                """,
                (device_id, attribute, before),
            ).fetchone()
        if row is None:
            return None
        event_id, num, flag, unit, trigger, occurred_at = row
        value = flag if flag is not None else num
        return StateChange(event_id, device_id, attribute, value, unit, trigger, occurred_at)

    def state_points(self, device_id: str, attribute: str, start: datetime,
                     end: datetime) -> list[Point]:
        """same as measurement points but for state changes"""
        with self._pool.connection() as conn:
            rows = conn.execute(
                """
                SELECT occurred_at, num_value, bool_value
                FROM state_changes
                WHERE device_id = %s AND attribute = %s
                  AND occurred_at >= %s AND occurred_at < %s
                ORDER BY occurred_at
                """,
                (device_id, attribute, start, end),
            ).fetchall()
        return [Point(t, flag if flag is not None else num) for t, num, flag in rows]


    def energy(self, start: datetime, end: datetime, step: timedelta,
               max_gap: timedelta) -> dict[str, list[Point]]:
        with self._pool.connection() as conn:
            rows = conn.execute(
                """
                WITH samples AS (
                    SELECT device_id, num_value AS watts, measured_at AS t,
                           -- LEAST skips NULL, so the last sample just gets max_gap
                           LEAST(LEAD(measured_at) OVER (PARTITION BY device_id ORDER BY measured_at),
                                 measured_at + %(gap)s) AS until
                    FROM measurements
                    WHERE metric = 'power' AND num_value IS NOT NULL
                      AND measured_at > %(start)s - %(gap)s AND measured_at < %(end)s
                ),
                segments AS (
                    SELECT device_id, watts,
                           GREATEST(t, %(start)s) AS a, LEAST(until, %(end)s) AS b
                    FROM samples
                )
                SELECT s.device_id, k.bucket,
                       sum(s.watts * extract(epoch FROM LEAST(s.b, k.bucket + %(step)s)
                                                        - GREATEST(s.a, k.bucket))) / 3600000
                FROM segments s
                -- a segment is at most max_gap long, so it touches one or two intervals
                CROSS JOIN LATERAL generate_series(
                    date_bin(%(step)s, s.a, %(start)s), s.b, %(step)s) AS k(bucket)
                WHERE s.a < s.b AND k.bucket < s.b
                GROUP BY s.device_id, k.bucket
                ORDER BY s.device_id, k.bucket
                """,
                {"start": start, "end": end, "step": step, "gap": max_gap},
            ).fetchall()
        result: dict[str, list[Point]] = {}
        for device_id, bucket, kwh in rows:
            result.setdefault(device_id, []).append(Point(bucket, kwh))
        return result

    def close(self) -> None:
        self._pool.close()
