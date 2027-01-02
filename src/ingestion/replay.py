import json
import os
import time
from pathlib import Path

import httpx

from ingestion.signing import sign

URL = "http://127.0.0.1:8000/webhooks/billing"
FIXTURE_FILE = Path(__file__).resolve().parents[2] / "fixtures" / "replay_events.jsonl"


def main() -> None:
    secret = os.environ["WEBHOOK_SECRET"]
    lines = FIXTURE_FILE.read_text(encoding="utf-8").splitlines()

    with httpx.Client(timeout=30) as client:
        for line in lines:
            if not line.strip():
                continue
            fixture = json.loads(line)
            body = json.dumps(fixture["payload"]).encode()
            timestamp = int(time.time())
            # Use the fixture's own signature if it has one, otherwise sign properly.
            signature = fixture.get("signature") or sign(body, secret, timestamp)
            headers = {
                "X-Webhook-Timestamp": str(timestamp),
                "X-Webhook-Signature": signature,
            }
            response = client.post(URL, content=body, headers=headers)
            print(f"{fixture['fixture_case']}: {response.status_code}")


if __name__ == "__main__":
    main()
