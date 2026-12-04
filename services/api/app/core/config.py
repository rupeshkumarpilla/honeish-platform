"""Settings from HONEISH_* environment variables. Development defaults only; production refuses unsafe values."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

LOCAL_DATABASE_URL = "postgresql+psycopg://honeish:honeish-local-dev@127.0.0.1:5434/honeish"
DEV_SECRET_PLACEHOLDER = "local-development-only-not-a-secret"  # noqa: S105 (documented placeholder)
_HERE = Path(__file__).resolve()
# Monorepo root in development; inside the container image the tree is shallower (/app/app/core).
REPO_ROOT = _HERE.parents[4] if len(_HERE.parents) > 4 else Path("/app")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="HONEISH_", env_file=".env", extra="ignore")

    env: Literal["development", "test", "staging", "production"] = "development"
    database_url: str = LOCAL_DATABASE_URL
    cors_origins: Annotated[list[str], NoDecode] = Field(default_factory=lambda: ["http://localhost:3000"])
    secret_key: str = DEV_SECRET_PLACEHOLDER
    session_ttl_minutes: int = Field(default=480, ge=5, le=7 * 24 * 60)
    cookie_secure: bool = False
    public_rate_limit: int = Field(default=8, ge=1)
    public_rate_window_seconds: int = Field(default=3600, ge=60)
    login_rate_limit: int = Field(default=10, ge=1)
    login_rate_window_seconds: int = Field(default=900, ge=60)
    trusted_proxy_count: int = Field(default=0, ge=0, le=5)
    max_body_bytes: int = Field(default=65_536, ge=1024)
    max_upload_bytes: int = Field(default=200 * 1024 * 1024, ge=1024)
    max_cv_bytes: int = Field(default=5 * 1024 * 1024, ge=1024)

    # Storage: "local" (default) or "s3" (S3-compatible, e.g. MinIO, R2, Wasabi). Data lives outside the source tree.
    storage_backend: Literal["local", "s3"] = "local"
    storage_root: Path = REPO_ROOT / "data" / "storage"
    s3_bucket: str | None = None
    s3_endpoint_url: str | None = None
    s3_region: str | None = None
    public_media_base_url: str = "/media"

    # ERPNext sync. The connector authenticates to this API with an HMAC key; it alone talks to ERPNext.
    connector_key: str = DEV_SECRET_PLACEHOLDER
    erp_url: str = "http://127.0.0.1:8080"
    erp_site: str = "frontend"
    erp_api_key: str | None = None
    erp_api_secret: str | None = None
    erp_timeout_seconds: float = 15.0
    erp_test_prefix: str = "HONEISH-TEST"
    # Which ERPNext the connector writes to. true = the isolated demo site (synthetic DEMO names are used as defaults);
    # false = the company's real books: every name below must be set, demo/test records are never sent.
    erp_is_demo: bool = False
    erp_company: str | None = None
    erp_company_abbr: str | None = None
    erp_tax_template: str | None = None  # Sales Taxes and Charges Template applied to website orders
    erp_shipping_account: str | None = None  # account for shipping charged on orders
    erp_warehouse: str | None = None
    erp_price_list_retail: str = "Standard Selling"
    erp_price_list_wholesale: str | None = None
    erp_customer_group_retail: str | None = None
    erp_customer_group_wholesale: str | None = None
    erp_territory: str = "India"
    erp_mode_of_payment: str | None = None

    # Optional bootstrap of the first administrator (break-glass account, see docs/erpnext.md).
    bootstrap_admin_email: str | None = None

    site_url: str = "http://localhost:3000"

    # Commerce: off unless the deployment enables it. Payments use the simulated provider unless a real provider's
    # sandbox/live keys are configured AND the owner has approved activating it.
    commerce_enabled: bool = False
    payment_provider: Literal["simulated", "razorpay"] = "simulated"
    razorpay_key_id: str | None = None
    razorpay_key_secret: str | None = None
    razorpay_webhook_secret: str | None = None

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip().rstrip("/") for origin in value.split(",") if origin.strip()]
        return value

    @property
    def is_production_like(self) -> bool:
        return self.env in {"staging", "production"}

    def validate_for_runtime(self) -> None:
        if not self.is_production_like:
            return
        problems = []
        for name in ("secret_key", "connector_key"):
            value = getattr(self, name)
            if value == DEV_SECRET_PLACEHOLDER or len(value) < 32:
                problems.append(f"HONEISH_{name.upper()} must be a random value of at least 32 characters")
        if not self.cookie_secure:
            problems.append("HONEISH_COOKIE_SECURE must be true")
        if self.database_url == LOCAL_DATABASE_URL:
            problems.append("HONEISH_DATABASE_URL must point at the environment's database")
        if any(origin.startswith("http://") for origin in self.cors_origins):
            problems.append("HONEISH_CORS_ORIGINS must only contain https origins")
        if self.storage_backend == "s3" and not self.s3_bucket:
            problems.append("HONEISH_S3_BUCKET is required for the s3 storage backend")
        if problems:
            raise RuntimeError("Unsafe configuration: " + "; ".join(problems))


@lru_cache
def get_settings() -> Settings:
    return Settings()
