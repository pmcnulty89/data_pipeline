from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, TypeAdapter


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


# --- data models, one per event type ---
class OrderCreatedData(StrictModel):
    order_id: Annotated[str, Field(pattern=r"^ord_[A-Za-z0-9_]+$")]
    customer_id: Annotated[str, Field(pattern=r"^cus_[A-Za-z0-9_]+$")]
    currency: Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
    amount_cents: Annotated[int, Field(gt=0)]
    status: Literal["created"]


class PaymentSucceededData(StrictModel):
    order_id: Annotated[str, Field(pattern=r"^ord_[A-Za-z0-9_]+$")]
    customer_id: Annotated[str, Field(pattern=r"^cus_[A-Za-z0-9_]+$")]
    currency: Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
    amount_cents: Annotated[int, Field(gt=0)]


class RefundIssuedData(StrictModel):
    refund_id: Annotated[str, Field(pattern=r"^ref_[A-Za-z0-9_]+$")]
    order_id: Annotated[str, Field(pattern=r"^ord_[A-Za-z0-9_]+$")]
    currency: Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
    amount_cents: Annotated[int, Field(gt=0)]
    reason: str | None = None


# --- envelope ---
class EventBase(StrictModel):
    event_id: Annotated[str, Field(min_length=8)]
    event_version: Literal[1]
    occurred_at: AwareDatetime
    source: Annotated[str, Field(min_length=1)]
    idempotency_key: Annotated[str, Field(min_length=5)]


class OrderCreatedEvent(EventBase):
    event_type: Literal["order.created"]
    data: OrderCreatedData


class PaymentSucceededEvent(EventBase):
    event_type: Literal["payment.succeeded"]
    data: PaymentSucceededData


class RefundIssuedEvent(EventBase):
    event_type: Literal["refund.issued"]
    data: RefundIssuedData


# --- union: event_type picks the class ---
Event = Annotated[
    OrderCreatedEvent | PaymentSucceededEvent | RefundIssuedEvent,
    Field(discriminator="event_type"),
]
event_adapter: TypeAdapter[Event] = TypeAdapter(Event)


def parse_event(raw: bytes | str) -> Event:
    return event_adapter.validate_json(raw)
