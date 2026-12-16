import asyncio
import logging
import random
from datetime import datetime, timedelta, timezone
from uuid import UUID

from app.models.enums import FailureReason, PaymentStatus, WebhookEventType
from app.models.schemas import PaymentRequest, PaymentResponse
from app.services.webhook_service import webhook_service
from app.store.memory_store import store

logger = logging.getLogger(__name__)

FAILURE_REASON = list(FailureReason)


class PaymentService:

    def __init__(self):
        self._background_tasks: set[asyncio.Task] = set()

    async def process_payment(self, request: PaymentRequest) -> PaymentResponse:
        """
        Simulate payment processing with configurable outcomes:
        - Immediate SUCCESS
        - Immediate FAILURE
        - PENDING → async resolution via webhook
        """
        config = store.get_config()

        # Idempotency check
        existing = store.get_payment_by_idempotency(request.idempotency_key)
        if existing:
            logger.info(
                "Idempotent replat for key: %s -> %s",
                request.idempotency_key, existing.provider_id
            )
            return existing

        # Determine outcome
        roll = random.random()

        if roll < config.success_rate:
            # Immediate success
            payment = PaymentResponse(
                reference_id=request.reference_id,
                status=PaymentStatus.COMPLETED,
                amount=request.amount,
                currency=request.currency,
                payment_method=request.payment_method,
                message="Payment processed successfully"
            )
            logger.info(
                "Payment %s -> COMPLETED (immediate)",
                payment.provider_id
            )

        elif roll < config.success_rate + config.pending_rate:
            # Async processing - will resolve via webhook
            delay = random.randint(
                config.min_processing_seconds,
                config.max_processing_seconds
            )
            payment = PaymentResponse(
                reference_id=request.reference_id,
                status=PaymentStatus.PROCESSING,
                amount=request.amount,
                currency=request.currency,
                payment_method=request.payment_method,
                message="Payment is being processed",
                estimated_completion=datetime.now(timezone.utc) + timedelta(seconds=delay),
            )
            logger.info(
                "Payment %s -> PROCESSING (resolves in %ds)",
                payment.provider_id, delay
            )

            # Schedule async resolution
            task = asyncio.create_task(
                self._resolve_async_payment(
                    payment.provider_id, delay, config.async_success_rate
                )
            )
            self._background_tasks.add(task)
            task.add_done_callback(self._background_tasks.discard)

        else:
            # Immediate failure
            reason = random.choice(FAILURE_REASON)
            payment = PaymentResponse(
                reference_id=request.reference_id,
                status=PaymentStatus.FAILED,
                amount=request.amount,
                currency=request.currency,
                payment_method=request.payment_method,
                failure_reason=reason,
                message=f"Payment failed: {reason.value}",
            )
            logger.info(
                "Payment %s -> FAILED (%s)",
                payment.provider_id, reason.value
            )

        # Tag with idempotency key (internal tracking)
        payment._idempotency_key = request.idempotency_key
        store.save_payment(payment)

        return payment

    def get_payment_status(self, provider_id: UUID) -> PaymentResponse:
        payment = store.get_payment(provider_id)
        if not payment:
            raise ValueError(f"Payment not found: {provider_id}")
        return payment

    async def reverse_payment(self, provider_id: UUID) -> PaymentResponse:
        """Simulate payment reversal/refund."""
        payment = store.get_payment(provider_id)
        if not payment:
            raise ValueError(f"Payment not found: {provider_id}")

        if payment.status != PaymentStatus.COMPLETED:
            raise ValueError(
                f"Can only reverse COMPLETED payments. "
                f"Current status: {payment.status}"
            )

        payment.status = PaymentStatus.REVERSED
        payment.message = "Payment reversed successfully"
        store.update_payment_status(provider_id, payment)

        logger.info("Payment %s -> REVERSED", provider_id)

        # Send webhook
        await webhook_service.send_webhook(
            WebhookEventType.PAYMENT_REVERSED,
            {
                "provider_id": str(provider_id),
                "reference_id": payment.reference_id,
                "status": PaymentStatus.REVERSED.value,
                "amount": str(payment.amount),
                "currency": payment.currency,
                "reversed_at": datetime.now(timezone.utc).isoformat(),
            },
        )

        return payment

    async def _resolve_async_payment(
            self, provider_id: UUID, delay: int, success_rate: float
    ) -> None:
        """Background task: resolve a pending payment after delay."""
        await asyncio.sleep(delay)

        payment = store.get_payment(provider_id)
        if not payment or payment.status != PaymentStatus.PROCESSING:
            return

        roll = random.random()

        if roll < success_rate:
            payment.status = PaymentStatus.COMPLETED
            payment.message = "Payment processed successfully (async)"
            event_type = WebhookEventType.PAYMENT_REVERSED
            logger.info("Async payment %s -> COMPLETED", provider_id)
        else:
            reason = random.choice(FAILURE_REASON)
            payment.status = PaymentStatus.FAILED
            payment.failure_reason = reason
            payment.message = f"Payment failed (async): {reason.value}"
            event_type = WebhookEventType.PAYMENT_FAILED
            logger.info("Async payment %s -> FAILED(%s)", provider_id, reason)

        store.update_payment_status(provider_id, payment)

        # Send webhook callback to FinCore
        await webhook_service.send_webhook(
            event_type,
            {
                "provider_id": str(provider_id),
                "reference_id": payment.reference_id,
                "status": payment.status.value,
                "amount": str(payment.amount),
                "currency": payment.currency,
                "failure_reason": (
                    payment.failure_reason.value if payment.failure_reason else None
                ),
                "completed_at": datetime.now(timezone.utc).isoformat(),
            },
        )


payment_service = PaymentService()
