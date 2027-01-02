import json
from pathlib import Path

import pytest
from pydantic import ValidationError

# The real parser. Importing it is what makes this test protect your receiver.
from ingestion.events import parse_event

# Build the path from this file's location, so the test works
# no matter which folder you run pytest from.
FIXTURE_FILE = Path(__file__).resolve().parents[1] / "fixtures" / "replay_events.jsonl"


def load_fixtures() -> list[dict]:
    lines = FIXTURE_FILE.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


# --- Find which fields the parser rejects ---
# Returns the names of the bad fields, or [] if the payload parses.
def failed_fields(payload: dict) -> list[str]:
    try:
        parse_event(json.dumps(payload))
    except ValidationError as e:
        # One ValidationError can hold several errors. Each has a "loc" (location),
        # such as ("order.created", "data", "amount_cents").
        return sorted(
            str(err["loc"][-1]) if err["loc"] else "event_type" for err in e.errors()
        )
    return []


# --- Run one test per fixture ---
# parametrize calls the test once for each item in the list.
# ids names each run after its fixture_case, so a failure shows which one broke.
# load_fixtures() runs while pytest is collecting tests, before any test starts,
# so a broken line in the file shows up as a collection error, not a test failure.
@pytest.mark.parametrize("fixture", load_fixtures(), ids=lambda f: f["fixture_case"])
def test_replay_fixture(fixture):
    # Compare the exact fields, not just "did it fail?", so a payload
    # rejected for the wrong reason doesn't pass by accident.
    # Both sides are sorted so the order of the errors doesn't matter.
    assert failed_fields(fixture["payload"]) == sorted(fixture["expect_error_fields"])
