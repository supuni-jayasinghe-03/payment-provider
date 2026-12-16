from pydantic.v1 import BaseSettings

class Settings(BaseSettings):
    app_name: str = "Payment Provider Simulator"
    app_version: str = "1.0.0"
    host: str = "0.0.0.0"
    port: int = 9090
    fincore_webhook_url: str = "http://localhost:8080/api/v1/webhooks/payment"
    webhook_max_retries: int = 3
    webhook_retry_delay_seconds: int = 5

    class Config:
        env_file = ".env"


settings = Settings()