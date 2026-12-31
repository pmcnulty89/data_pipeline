CREATE SCHEMA IF NOT EXISTS raw;

CREATE TABLE IF NOT EXISTS raw.webhook_events (
    delivery_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    received_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    event_id        TEXT NOT NULL,
    event_type      TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    payload         JSONB NOT NULL
);

CREATE TABLE IF NOT EXISTS raw.webhook_dead_letter (
    delivery_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    error       TEXT NOT NULL,
    body        BYTEA NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_webhook_events_received_at
    ON raw.webhook_events (received_at DESC);

CREATE INDEX IF NOT EXISTS idx_webhook_events_event_id
    ON raw.webhook_events (event_id);

CREATE INDEX IF NOT EXISTS idx_webhook_dead_letter_received_at
    ON raw.webhook_dead_letter (received_at DESC);