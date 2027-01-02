import os

from ingestion.postgres_store import PostgresStore
from ingestion.receiver import create_app

app = create_app(
    secret=os.environ["WEBHOOK_SECRET"],
    store=PostgresStore(os.environ["DATABASE_URL"]),
)
