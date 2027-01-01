import time

import psycopg

from fastapi import FastAPI, Request, Response
from pydantic import ValidationError

from ingestion.events import parse_event
from ingestion.signing import verify


class InMemoryStore:
    def __init__(self) -> None:
        self.raw: list[bytes] = []
        self.dead_letter: list[tuple[bytes, str]] = []

    def save_event(self, event, body: bytes) -> None:
        self.raw.append(body)

    def save_dead_letter(self, body: bytes, error: str) -> None:
        self.dead_letter.append((body, error))

def save_request(store: InMemoryStore, body: bytes) -> None:
    try:
        event = parse_event(body)
    except ValidationError as exc:
        error = exc.json(include_input=False, include_url=False)
        store.save_dead_letter(body, error)
        return

    try:
        store.save_event(event, body)
    except psycopg.DataError:
        # Retrying would fail the same way every time, so set it aside.
        store.save_dead_letter(body, "payload cannot be stored as jsonb")        

def create_app(secret: str, store: InMemoryStore) -> FastAPI:
    app = FastAPI()

    @app.post("/webhooks/billing")
    async def receive_billing_webhook(request: Request) -> Response:
        # 1. Both headers must exist, and the timestamp must be a number.
        signature = request.headers.get("X-Webhook-Signature")
        timestamp_header = request.headers.get("X-Webhook-Timestamp")
        if signature is None or timestamp_header is None:
            return Response(status_code=401)
        try:
            timestamp = int(timestamp_header)
        except ValueError:
            return Response(status_code=401)

        # 2. Check the signature against the exact bytes that were sent.
        body = await request.body()
        if not verify(body, secret, timestamp, signature, now=int(time.time())):
            return Response(status_code=401)

        # 3. The sender is genuine, so keep the body even if the event is bad.
        try:
            save_request(store, body)
        except psycopg.OperationalError:
            # The database is unavailable. A retry may work, so ask for one.
            return Response(status_code=503)
        return Response(status_code=202)
    
    return app