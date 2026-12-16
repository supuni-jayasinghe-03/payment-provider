import asyncio
import hmac
import logging

import httpx

from app.config import settings
from app.models.enums import WebhookEventType
from app.models.schemas import WebhookDeliveryLog, WebhookPayload
from app.store.memory_store import store

logger = logging.getLogger(__name__)


class WebhookService:

    def __init__(self):
        self._deliver_logs: list[WebhookDeliveryLog] = []

    async def send_webhook(self, event_type: WebhookEventType, data: dict) -> bool:

        webhook = store.get_webhook()
        if not webhook:
            logger.warning("No webhook registered - skipping %s", event_type.value)
            return False

        if event_type not in webhook.events:
            logger.info(
                "Event %s not subscribed -skipping", event_type.value
            )
            return False

        payload = WebhookPayload(event_type=event_type, data=data)
        payload_json = payload.model_dump_json()

        # Build header
        headers = {"Content-Type": "application/json"}
        if webhook.secret:
            signature = hmac.new(
                webhook.secret.encode(),
                payload_json.encode(),
                "sha256",
            ).hexdigest()
            headers["X-Webhook-Signature"] = f"sha256={signature}"

        # Retry with backoff
        for attempt in range(1, settings.webhook_max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.post(
                        webhook.url,
                        content=payload_json,
                        headers=headers,
                    )

                log_entry = WebhookDeliveryLog(
                    event_id=payload.event_id,
                    url=webhook.url,
                    status_code=response.status_code,
                    success=200 <= response.status_code < 300,
                    attempt=attempt,
                )
                self._deliver_logs.append(log_entry)

                if 200 <= response.status_code < 300:
                    logger.info(
                        "Webhook delivered: %s → %s (attempt %d)",
                        event_type.value, webhook.url, attempt,
                    )
                    return True

                logger.warning(
                    "Webhook failed: %s → %d (attempt %d/%d)",
                    event_type.value, response.status_code,
                    attempt, settings.webhook_max_retries,
                )

            except Exception as e:
                log_entry = WebhookDeliveryLog(
                    event_id=payload.event_id,
                    url=webhook.url,
                    success=False,
                    attempt=attempt,
                    error=str(e),
                )
                self._deliver_logs.append(log_entry)
                logger.exception(
                    "Webhook error: %s → %s (attempt %d/%d)",
                    event_type.value, str(e),
                    attempt, settings.webhook_max_retries,
                )

            # Backoff before retry
            if attempt < settings.webhook_max_retries:
                delay = settings.webhook_retry_delay_seconds * attempt
                await asyncio.sleep(delay)

        logger.error(
            "Webhook delivery failed after %d attempts: %s",
            settings.webhook_max_retries, event_type.value,
        )
        return False

    def get_delivery_logs(self) -> list[WebhookDeliveryLog]:
        return list(self._deliver_logs)

    def clear_logs(self) -> None:
        self._deliver_logs.clear()


webhook_service = WebhookService()