import logging
from contextlib import asynccontextmanager

from app.config import settings
from app.routes import payments, webhooks
from fastapi import FastAPI

# Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI):
    # Startup
    logger.info(
        "%s v%s started on port %d",
        settings.app_name, settings.app_version, settings.port,
    )
    logger.info(
        "Default webhook URL: %s", settings.fincore_webhook_url
    )
    yield
    # Shutdown
    logger.info("Shutting down %s", settings.app_name)

# App
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Simulates an external payment provider (like Stripe/Adyen). "
        "Configurable success/failure rates and async webhook callbacks."
    ),
    lifespan=lifespan,
)

app.include_router(payments.router)
app.include_router(webhooks.router)


@app.get("/health", tags=["Health"])
async def health_check():
    """Simulate health check."""
    return {"status": "UP", "service": settings.app_name}

