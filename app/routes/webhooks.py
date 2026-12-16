from app.models.schemas import WebhookRegistration, SimulatorConfig, WebhookDeliveryLog
from app.services.webhook_service import webhook_service
from app.store.memory_store import store
from fastapi import APIRouter, HTTPException
from starlette import status

router = APIRouter(prefix="/api/v1/config", tags=["Configuration"])


# Webhook Registration

@router.post("/webhook", status_code=status.HTTP_201_CREATED)
async def register_webhook(registration: WebhookRegistration):
    """Register a webhook URL for payment event callbacks."""
    store.set_webhook(registration)
    return {
        "message": "Webhook registered",
        "url": registration.url,
        "events": [e.value for e in registration.events],
    }


@router.get("/webhook")
async def get_webhook():
    """Get current webhook configuration."""
    webhook = store.get_webhook()
    if not webhook:
        raise HTTPException(status_code=404, detail="No webhook registered")
    return webhook


@router.delete("/webhook", status_code=204)
async def remove_webhook():
    """Remove webhook registration."""
    store.clear_webhook()


# Webhook Delivery Logs

@router.get("/webhook/logs", response_model=list[WebhookDeliveryLog])
async def get_webhook_logs():
    """View webhook delivery history."""
    return webhook_service.get_delivery_logs()


@router.delete("/webhook/logs", status_code=204)
async def clear_webhook_logs():
    """Clear webhook delivery logs."""
    webhook_service.clear_logs()


# Simulator Config

@router.get("/simulator", response_model=SimulatorConfig)
async def get_simulator_config():
    """Get current simulator configuration (success/failure rates)."""
    return store.get_config()


@router.put("/simulator", response_model=SimulatorConfig)
async def update_simulator_config(config: SimulatorConfig):
    """Update simulator behavior (success/failure/pending rates)."""
    if config.success_rate + config.pending_rate > 1.0:
        raise HTTPException(
            status_code=400,
            detail="success_rate + pending_rate must be <= 1.0",
        )
    store.set_config(config)
    return config