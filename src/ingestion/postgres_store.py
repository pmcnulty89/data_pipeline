import psycopg

from ingestion.events import Event


class PostgresStore:
    def __init__(self, dsn: str) -> None:
        self.dsn = dsn

    def save_event(self, event: Event, body: bytes) -> None:
        with psycopg.connect(self.dsn) as conn:
            conn.execute(
                """
                INSERT INTO raw.webhook_events (event_id, event_type, idempotency_key, payload)
                VALUES (%s, %s, %s, %s::jsonb)
                """,
                (
                    event.event_id,
                    event.event_type,
                    event.idempotency_key,
                    body.decode(),
                ),
            )

    def save_dead_letter(self, body: bytes, error: str) -> None:
        with psycopg.connect(self.dsn) as conn:
            conn.execute(
                "INSERT INTO raw.webhook_dead_letter (body, error) VALUES (%s, %s)",
                (body, error),
            )
