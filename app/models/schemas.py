from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional
from uuid import UUID, uuid4

from app.models.enums import PaymentMethod, PaymentStatus, FailureReason, WebhookEventType
from pydantic import BaseModel, Field


# PAYMENT REQUEST / RESPONSE
class PaymentRequest(BaseModel):
    reference_id: str = Field(..., description="FinCore's payment external ID")
    amount: Decimal = Field(..., gt=0, max_digits=19, decimal_places=4)
    currency: str = Field(..., min_length=3, max_length=3)
    payment_method: PaymentMethod
    description: Optional[str] = None
    idempotency_key: str = Field(..., description="Client-provided idempotency key")


class PaymentResponse(BaseModel):
    provider_id: UUID = Field(default_factory=uuid4)
    reference_id: str
    status: PaymentStatus
    amount: Decimal
    currency: str
    payment_method: PaymentMethod
    failure_reason: Optional[FailureReason] = None
    message: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    estimated_completion: Optional[datetime] = None



class PaymentStatusResponse(BaseModel):
    provider_id: UUID
    reference_id: str
    status: PaymentStatus
    failure_reason: Optional[FailureReason] = None
    updated_at: datetime


# WEBHOOK
class WebhookRegistration(BaseModel):
    url: str = Field(..., description="Callback URL for webhook delivery")
    events: list[WebhookEventType] = Field(
        default_factory=lambda: list(WebhookEventType),
        description="Event types to subscribe to",
    )
    secret: Optional[str] = Field(None, description="Shared secret for HMAC signature verification")


class WebhookPayload(BaseModel):
    event_id: UUID = Field(default_factory=uuid4)
    event_type: WebhookEventType
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    data: dict


class WebhookDeliveryLog(BaseModel):
    event_id: UUID
    url: str
    status_code: Optional[int] = None
    success: bool
    attempt: int
    error: Optional[str] = None
    delivered_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# SIMULATOR CONFIGURATION
class SimulatorConfig(BaseModel):
    success_rate: float = Field(
        default=0.8, ge=0.0, le=1.0,
        description="Probability of immediate success (0.0 to 1.0)"
    )
    pending_rate: float = Field(
        default=0.15, ge=0.0, le=1.0,
        description="Probability of async/pending processing"
    )
    # failure_rate is implicit: 1.0 - success_rate - pending_rate
    min_processing_seconds: int = Field(
        default=2, ge=1,
        description="Minimum async processing delay"
    )
    max_processing_seconds: int = Field(
        default=10, ge=1,
        description="Maximum async processing delay"
    )
    async_success_rate: float = Field(
        default=0.9, ge=0.0, le=1.0,
        description="Probability of async payment succeeding after pending"
    )

