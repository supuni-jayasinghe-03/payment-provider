import threading
from typing import Optional
from uuid import UUID

from app.models.schemas import PaymentResponse, WebhookRegistration, SimulatorConfig


class MemoryStore:
    """Thread-safe in-memory storage. No database needed for a simulator."""

    def __init__(self):
        self._payments: dict[UUID, PaymentResponse] = {}
        self._idempotency: dict[str, UUID] = {}
        self._webhook: Optional[WebhookRegistration] = None
        self._config = SimulatorConfig()
        self._lock = threading.Lock()

    # Payments

    def save_payment(self, payment: PaymentResponse) -> None:
        with self._lock:
            self._payments[payment.provider_id] = payment
            self._idempotency[payment.reference_id + ":" + str(payment.amount)] = payment.provider_id

    def get_payment(self, payment_id: UUID) -> Optional[PaymentResponse]:
        with self._lock:
            return self._payments.get(payment_id)

    def get_payment_by_idempotency(self, idempotency_key: str) -> Optional[PaymentResponse]:
        with self._lock:
            # Find by idempotency key stored on creation
            for payment in self._payments.values():
                if hasattr(payment, '_idempotency_key') and \
                        payment._idempotency_key == idempotency_key:
                    return payment
            return None

    def update_payment_status(self, provider_id: UUID,
                              payment: PaymentResponse) -> None:
        with self._lock:
            self._payments[provider_id] = payment

    def list_payments(self) -> list[PaymentResponse]:
        with self._lock:
            return list(self._payments.values())

    # ── Webhook ──

    def set_webhook(self, webhook: WebhookRegistration) -> None:
        with self._lock:
            self._webhook = webhook

    def get_webhook(self) -> Optional[WebhookRegistration]:
        with self._lock:
            return self._webhook

    def clear_webhook(self) -> None:
        with self._lock:
            self._webhook = None

    # ── Config ──

    def get_config(self) -> SimulatorConfig:
        with self._lock:
            return self._config

    def set_config(self, config: SimulatorConfig) -> None:
        with self._lock:
            self._config = config


store = MemoryStore()
