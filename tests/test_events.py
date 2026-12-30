import json

import pytest
from pydantic import ValidationError

from ingestion.events import OrderCreatedEvent, parse_event


def order_event() -> dict:
    return {
        "event_id": "evt_00001",
        "event_type": "order.created",
        "event_version": 1,
        "occurred_at": "2026-12-29T19:00:00Z",
        "source": "shop",
        "idempotency_key": "key_00001",
        "data": {
            "order_id": "ord_1",
            "customer_id": "cus_1",
            "currency": "USD",
            "amount_cents": 1999,
            "status": "created",
        },
    }


def test_accepts_valid_event():
    assert isinstance(parse_event(json.dumps(order_event())), OrderCreatedEvent)


def test_rejects_zero_amount():
    event = order_event()
    event["data"]["amount_cents"] = 0
    with pytest.raises(ValidationError) as exc:
        parse_event(json.dumps(event))
    fields = [error["loc"][-1] for error in exc.value.errors()]
    assert fields == ["amount_cents"]

def test_rejects_negative_amount ():
    event = order_event()
    event["data"]["amount_cents"] = -1
    with pytest.raises(ValidationError) as exc:
        parse_event(json.dumps(event))
    fields = [error["loc"][-1] for error in exc.value.errors()]
    assert fields == ["amount_cents"]  


def test_rejects_order_data_on_refund_event():
    event = order_event()
    event["event_type"] = "refund.issued"
    with pytest.raises(ValidationError):
        parse_event(json.dumps(event))

def test_rejects_refunded_status_on_created_order():
    event = order_event()
    event["data"]["status"] = "refunded"
    with pytest.raises(ValidationError) as exc:
        parse_event(json.dumps(event))
    fields = [error["loc"][-1] for error in exc.value.errors()]
    assert fields == ["status"]      