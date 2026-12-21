"""SahAI application configuration. Secrets stay on the backend."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore", hide_input_in_errors=True,
        protected_namespaces=("model_validate", "model_dump"),
    )

    database_url: str = "sqlite:///./data/sahai.db"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    monthly_api_budget_inr: float = 1500.0
    daily_api_request_limit: int = 80
    gemini_input_cost_per_1k_inr: float = 0.04
    gemini_output_cost_per_1k_inr: float = 0.16
    budget_soft_threshold: float = 0.80
    budget_hard_threshold: float = 0.95
    simulate_sms: bool = True
    supervisor_phone: str = ""
    model_path: str = "backend/app/ml/artifacts/risk_model.joblib"
    whisper_model: str = "tiny"
    whisper_enabled: bool = False
    vector_store_path: str = "data/vector_store"
    auth_secret: str = Field(min_length=32, repr=False)
    auth_token_hours: int = Field(default=1, ge=1, le=24)
    remote_operations_mode: bool = True
    stale_after_seconds: int = 120
    log_level: str = "INFO"
    who_chunks_path: str = "data/who_pnc_chunks.json"

    @property
    def resolved_model_path(self) -> Path:
        p = Path(self.model_path)
        return p if p.is_absolute() else ROOT / p

    @property
    def resolved_who_chunks(self) -> Path:
        p = Path(self.who_chunks_path)
        return p if p.is_absolute() else ROOT / p

    @property
    def resolved_db_url(self) -> str:
        if self.database_url.startswith("sqlite:///./"):
            rel = self.database_url.replace("sqlite:///./", "")
            return f"sqlite:///{ROOT / rel}"
        return self.database_url


@lru_cache
def get_settings() -> Settings:
    return Settings()
