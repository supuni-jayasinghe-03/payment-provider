import logging
from uuid import UUID

from app.store.memory_store import store
from fastapi import APIRouter, HTTPException

from app.models.schemas import PaymentRequest, PaymentResponse
from app.services.payment_service import payment_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/payments", tags=["Payments"])


@router.post("", response_model=PaymentResponse, status_code=200)
async def process_payment(request: PaymentRequest):
    """
    Process a payment request.
    Returns immediate SUCCESS, FAILURE, or PROCESSING (async).
    Async payments resolve via webhook.
    """
    try:
        return await payment_service.process_payment(request)
    except Exception as e:
        logger.exception("Payment processing error: %s", str(e))
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{provider_id}", response_model=PaymentResponse)
async def get_payment(provider_id: UUID):
    """Get payment status by provider ID."""
    try:
        return payment_service.get_payment_status(provider_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/{provider_id}/reverse", response_model=PaymentResponse)
async def reverse_payment(provider_id: UUID):
    """Reverse/refund a completed payment."""
    try:
        return await payment_service.reverse_payment(provider_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("", response_model=list[PaymentResponse])
async def list_payments():
    """List all payments (for debugging)."""
    return store.list_payments()