CREATE TABLE IF NOT EXISTS measurements (
    event_id    TEXT PRIMARY KEY,
    device_id   TEXT NOT NULL,
    metric      TEXT NOT NULL,
    num_value   DOUBLE PRECISION,
    bool_value  BOOLEAN,
    unit        TEXT,
    measured_at TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK ((num_value IS NULL) <> (bool_value IS NULL))
);

CREATE INDEX IF NOT EXISTS measurements_series
    ON measurements (device_id, metric, measured_at);

CREATE TABLE IF NOT EXISTS state_changes (
    event_id    TEXT PRIMARY KEY,
    device_id   TEXT NOT NULL,
    attribute   TEXT NOT NULL,
    num_value   DOUBLE PRECISION,
    bool_value  BOOLEAN,
    unit        TEXT,
    trigger     TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK ((num_value IS NULL) <> (bool_value IS NULL))
);

CREATE INDEX IF NOT EXISTS state_changes_series
    ON state_changes (device_id, attribute, occurred_at);
