from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Mingle AI"
    app_env: str = "development"
    api_prefix: str = "/api"
    llm_provider: str = "ollama"
    database_url: str = "postgresql+psycopg://mingle:mingle_dev_password@localhost:5432/mingle"
    ollama_base_url: str = "http://localhost:11434"
    llm_model: str = "llama3.2:3b"
    embedding_model: str = "nomic-embed-text"
    llm_timeout_seconds: float = 120.0
    embedding_dimensions: int = 768
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
    ]
    session_secret: str = "development-only-change-this-session-secret"
    session_ttl_hours: int = 168
    otp_ttl_seconds: int = 60
    otp_resend_cooldown_seconds: int = 30
    otp_max_requests_per_window: int = 5
    otp_request_window_seconds: int = 3600
    email_provider: str = "console"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    sms_provider: str = "console"
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from: str = ""
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/api/auth/google/callback"
    apple_client_id: str = ""
    apple_team_id: str = ""
    apple_key_id: str = ""
    apple_private_key: str = ""
    apple_redirect_uri: str = "http://localhost:8000/api/auth/apple/callback"
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""
    subscription_price_inr: float = 100.0
    subscription_duration_days: int = 30
    cookie_secure: bool = False
    frontend_url: str = "http://localhost:5174"


@lru_cache
def get_settings() -> Settings:
    return Settings()
