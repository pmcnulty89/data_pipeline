import json
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "ingestion/schemas/webhook_event.v1.json"
FIXTURES_PATH = ROOT / "ingestion/fixtures/replay_events.jsonl"


def test_replay_fixtures_match_schema_expectations():
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)

    lines = FIXTURES_PATH.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 6

    for line in lines:
        row = json.loads(line)
        errors = list(validator.iter_errors(row["payload"]))
        if row["fixture_case"] == "malformed_payload_negative_cents":
            assert len(errors) > 0
        else:
            assert len(errors) == 0, f"{row['fixture_case']} failed: {[e.message for e in errors]}"