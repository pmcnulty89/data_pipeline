import json
import os
import time
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from ingestion.events import parse_event
from ingestion.postgres_store import PostgresStore
from ingestion.receiver import create_app
from ingestion.signing import sign

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_FILE = ROOT / "sql" / "001_raw_tables.sql"
FIXTURE_FILE = ROOT / "fixtures" / "replay_events.jsonl"


@pytest.fixture
def store() -> PostgresStore:
    dsn = os.environ["TEST_DATABASE_URL"]
    # Check before connecting, so TRUNCATE can never reach the real tables.
    if not dsn.endswith("_test"):
        pytest.fail("TEST_DATABASE_URL must end in _test")

    with psycopg.connect(dsn) as conn:
        conn.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
        conn.execute("TRUNCATE raw.webhook_events, raw.webhook_dead_letter")
    return PostgresStore(dsn)


@pytest.fixture
def valid_body() -> bytes:
    first_line = FIXTURE_FILE.read_text(encoding="utf-8").splitlines()[0]
    return json.dumps(json.loads(first_line)["payload"]).encode()


def test_saves_valid_event(store, valid_body):
    event = parse_event(valid_body)
    store.save_event(event, valid_body)

    with psycopg.connect(store.dsn) as conn:
        rows = conn.execute("SELECT event_id FROM raw.webhook_events").fetchall()
    assert rows == [(event.event_id,)]


def test_same_event_twice_gives_two_rows(store, valid_body):
    event = parse_event(valid_body)
    store.save_event(event, valid_body)
    store.save_event(event, valid_body)

    with psycopg.connect(store.dsn) as conn:
        rows = conn.execute("SELECT event_id FROM raw.webhook_events").fetchall()
    assert rows == [(event.event_id,), (event.event_id,)]


def test_dead_letter_keeps_exact_bytes(store):
    body = b"\xff\x00 not json"
    store.save_dead_letter(body, "some error")

    with psycopg.connect(store.dsn) as conn:
        rows = conn.execute(
            "SELECT body, error FROM raw.webhook_dead_letter"
        ).fetchall()
    assert rows == [(body, "some error")]


SECRET = "test-secret"
URL = "/webhooks/billing"
DEAD_DSN = "postgresql://postgres@127.0.0.1:1/nothing_test"  # nothing listens on port 1


def post_signed(store: PostgresStore, body: bytes) -> int:
    timestamp = int(time.time())
    headers = {
        "X-Webhook-Timestamp": str(timestamp),
        "X-Webhook-Signature": sign(body, SECRET, timestamp),
    }
    client = TestClient(create_app(SECRET, store))
    return client.post(URL, content=body, headers=headers).status_code


def test_database_down_returns_503(valid_body):
    assert post_signed(PostgresStore(DEAD_DSN), valid_body) == 503


def test_database_down_during_dead_letter_returns_503():
    assert post_signed(PostgresStore(DEAD_DSN), b"this is not json") == 503


def test_unstorable_event_lands_in_dead_letter(store, valid_body):
    payload = json.loads(valid_body) | {"source": "shop\u0000"}
    body = json.dumps(payload).encode()

    assert post_signed(store, body) == 202

    with psycopg.connect(store.dsn) as conn:
        events = conn.execute("SELECT event_id FROM raw.webhook_events").fetchall()
        dead = conn.execute(
            "SELECT body, error FROM raw.webhook_dead_letter"
        ).fetchall()
    assert events == []
    assert dead == [(body, "payload cannot be stored as jsonb")]
