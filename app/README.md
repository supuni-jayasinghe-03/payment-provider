# Payment Provider Simulator

A lightweight Python/FastAPI microservice that simulates an external payment provider (like Stripe or Adyen). Built as a companion service for the [FinCore Platform](https://github.com/supuni-jayasinghe-03/fincore) to demonstrate cross-language integration and distributed systems reliability.

## Overview

This simulator provides a realistic payment gateway API with:

- **Three payment outcomes** — immediate success, immediate failure, and async processing
- **Webhook callbacks** — async payments resolve via signed webhook delivery to your callback URL
- **Configurable behavior** — adjust success/failure/pending rates at runtime via REST API
- **Idempotency** — duplicate requests with the same key return the original result
- **Payment reversals** — simulate refunds on completed payments
- **HMAC-SHA256 webhook signatures** — verify webhook authenticity on the receiver side

## Tech Stack

- **Python 3.12**
- **FastAPI** — async web framework with auto-generated OpenAPI docs
- **Uvicorn** — ASGI server
- **httpx** — async HTTP client for webhook delivery
- **Pydantic v2** — request/response validation
- **Docker** — containerized deployment

## Getting Started

### Prerequisites

- Python 3.12+
- Docker (optional)

### Run Locally

```bash
# Clone the repository
git clone https://github.com/supuni-jayasinghe-03/fincore.git
cd payment-provider-simulator

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Start the server
uvicorn app.main:app --host 0.0.0.0 --port 9090 --reload
```

### Run with Docker

```bash
docker build -t payment-simulator .
docker run -p 9090:9090 payment-simulator
```

## API Endpoints

### Payments

| Method | Endpoint                          | Description                    |
|--------|-----------------------------------|--------------------------------|
| POST   | `/api/v1/payments`                | Process a payment              |
| GET    | `/api/v1/payments/{provider_id}`  | Get payment status             |
| GET    | `/api/v1/payments`                | List all payments              |
| POST   | `/api/v1/payments/{id}/reverse`   | Reverse a completed payment    |

### Configuration

| Method | Endpoint                      | Description                        |
|--------|-------------------------------|------------------------------------|
| POST   | `/api/v1/config/webhook`      | Register webhook callback URL      |
| GET    | `/api/v1/config/webhook`      | Get current webhook config         |
| DELETE | `/api/v1/config/webhook`      | Remove webhook registration        |
| GET    | `/api/v1/config/webhook/logs` | View webhook delivery history      |
| GET    | `/api/v1/config/simulator`    | Get current simulator settings     |
| PUT    | `/api/v1/config/simulator`    | Update success/failure/pending rates |

### Health

| Method | Endpoint   | Description   |
|--------|------------|---------------|
| GET    | `/health`  | Health check  |

## Usage

### 1. Register a Webhook

```bash
curl -X POST http://localhost:9090/api/v1/config/webhook \
  -H "Content-Type: application/json" \
  -d '{
    "url": "http://localhost:8080/api/v1/webhooks/payment",
    "events": ["PAYMENT_COMPLETED", "PAYMENT_FAILED", "PAYMENT_REVERSED"],
    "secret": "your-webhook-secret"
  }'
```

### 2. Process a Payment

```bash
curl -X POST http://localhost:9090/api/v1/payments \
  -H "Content-Type: application/json" \
  -d '{
    "reference_id": "pay-001",
    "amount": 100.00,
    "currency": "USD",
    "payment_method": "CARD",
    "description": "Order #1234",
    "idempotency_key": "idem-001"
  }'
```

### 3. Configure Simulator Behavior

```bash
# 100% failure rate — for testing error handling
curl -X PUT http://localhost:9090/api/v1/config/simulator \
  -H "Content-Type: application/json" \
  -d '{"success_rate": 0.0, "pending_rate": 0.0}'

# 100% async — for testing webhook processing
curl -X PUT http://localhost:9090/api/v1/config/simulator \
  -H "Content-Type: application/json" \
  -d '{"success_rate": 0.0, "pending_rate": 1.0, "async_success_rate": 0.5}'

# Reset to defaults
curl -X PUT http://localhost:9090/api/v1/config/simulator \
  -H "Content-Type: application/json" \
  -d '{"success_rate": 0.8, "pending_rate": 0.15, "async_success_rate": 0.9}'
```

## Payment Flow

```
Client (FinCore)                    Payment Simulator
────────────────                    ─────────────────

POST /payments ───────────────────→ process_payment()
  { amount, currency,                  │
    idempotency_key }                  ├─ Idempotency check
                                       ├─ Roll dice
                                       │
         ←──── COMPLETED ──────────────┤  (80% instant success)
         ←──── FAILED ─────────────────┤  (5%  instant failure)
         ←──── PROCESSING ─────────────┤  (15% async)
                                       │
                                       │  [background task]
                                       │  wait 2-10 seconds
                                       │  resolve payment
                                       │
         ←── webhook: COMPLETED ───────┤  (90% of async)
         ←── webhook: FAILED ──────────┘  (10% of async)
```

## Webhook Security

Webhooks include an `X-Webhook-Signature` header containing an HMAC-SHA256 hash of the payload, signed with the shared secret provided during webhook registration.

Verify on the receiver side:

```java
String payload = requestBody;
String expected = "sha256=" + HmacUtils.hmacSha256Hex(secret, payload);
boolean valid = expected.equals(signatureHeader);
```

## Default Configuration

| Parameter                | Default | Description                              |
|--------------------------|---------|------------------------------------------|
| `success_rate`           | 0.8     | Probability of immediate success         |
| `pending_rate`           | 0.15    | Probability of async processing          |
| `async_success_rate`     | 0.9     | Probability async payment succeeds       |
| `min_processing_seconds` | 2       | Minimum async delay                      |
| `max_processing_seconds` | 10      | Maximum async delay                      |
| Failure rate             | 0.05    | Implicit: 1 - success_rate - pending_rate|

## Docker Networking

When the simulator runs in Docker and needs to reach FinCore on the host:

```bash
# Use host.docker.internal instead of localhost
FINCORE_WEBHOOK_URL=http://host.docker.internal:8080/api/v1/webhooks/payment
```

## Project Structure

```
payment-provider-simulator/
├── app/
│   ├── main.py                 # FastAPI entry point with lifespan
│   ├── config.py               # Settings via pydantic-settings
│   ├── models/
│   │   ├── schemas.py          # Pydantic request/response models
│   │   └── enums.py            # Payment status and event enums
│   ├── routes/
│   │   ├── payments.py         # Payment processing endpoints
│   │   └── webhooks.py         # Webhook and config endpoints
│   ├── services/
│   │   ├── payment_service.py  # Core payment logic
│   │   └── webhook_service.py  # Webhook delivery with retry
│   └── store/
│       └── memory_store.py     # Thread-safe in-memory storage
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── .gitignore
└── README.md
```