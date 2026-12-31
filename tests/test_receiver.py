import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ingestion.receiver import InMemoryStore, create_app
from ingestion.signing import sign

SECRET = "test-secret"
URL = "/webhooks/billing"
# Use the same path as in test_replay_fixtures.py
FIXTURE_FILE = (
    Path(__file__).resolve().parents[1] / "fixtures" / "replay_events.jsonl"
)


def load_fixtures() -> list[dict]:
    lines = FIXTURE_FILE.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def signed_headers(body: bytes) -> dict[str, str]:
    timestamp = int(time.time())  # real time, because the receiver uses the real clock
    return {
        "X-Webhook-Timestamp": str(timestamp),
        "X-Webhook-Signature": sign(body, SECRET, timestamp),
    }


# pytest builds these fresh for each test, so no test sees another's data.
@pytest.fixture
def store() -> InMemoryStore:
    return InMemoryStore()


@pytest.fixture
def client(store: InMemoryStore) -> TestClient:
    return TestClient(create_app(SECRET, store))


@pytest.fixture
def valid_body() -> bytes:
    return json.dumps(load_fixtures()[0]["payload"]).encode()


def test_valid_event_lands_in_raw(client, store, valid_body):
    response = client.post(URL, content=valid_body, headers=signed_headers(valid_body))
    assert response.status_code == 202
    assert store.raw == [valid_body]
    assert store.dead_letter == []


def test_bad_signature_stores_nothing(client, store, valid_body):
    headers = signed_headers(valid_body) | {"X-Webhook-Signature": "invalid"}
    response = client.post(URL, content=valid_body, headers=headers)
    assert response.status_code == 401
    assert store.raw == []
    assert store.dead_letter == []


@pytest.mark.parametrize("missing", ["X-Webhook-Timestamp", "X-Webhook-Signature"])
def test_missing_header_is_rejected(client, store, valid_body, missing):
    headers = signed_headers(valid_body)
    del headers[missing]
    response = client.post(URL, content=valid_body, headers=headers)
    assert response.status_code == 401
    assert store.raw == []
    assert store.dead_letter == []


def test_non_numeric_timestamp_is_rejected(client, store, valid_body):
    headers = signed_headers(valid_body) | {"X-Webhook-Timestamp": "yesterday"}
    response = client.post(URL, content=valid_body, headers=headers)
    assert response.status_code == 401
    assert store.raw == []
    assert store.dead_letter == []


def test_signed_non_json_lands_in_dead_letter(client, store):
    body = b"this is not json"
    response = client.post(URL, content=body, headers=signed_headers(body))
    assert response.status_code == 202
    assert store.raw == []
    assert len(store.dead_letter) == 1
    saved_body, error = store.dead_letter[0]
    assert saved_body == body
    assert "json_invalid" in error


def test_replaying_all_fixtures(client, store):
    statuses = []
    for fixture in load_fixtures():
        body = json.dumps(fixture["payload"]).encode()
        headers = signed_headers(body)
        if "signature" in fixture:
            headers["X-Webhook-Signature"] = fixture["signature"]
        statuses.append(client.post(URL, content=body, headers=headers).status_code)

    assert len(store.raw) == 5
    assert len(store.dead_letter) == 1
    assert statuses.count(401) == 1
    assert statuses.count(202) == 6