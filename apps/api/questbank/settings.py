from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Reads apps/api/.env or the repo-root .env if present (missing files are
    # skipped). Real environment variables always win over the file.
    model_config = SettingsConfigDict(env_file=(".env", "../../.env"), extra="ignore")

    database_url: str
    anthropic_api_key: SecretStr
    # Off: no calls to Claude, and a photo counts when its code and place are right
    ai_enabled: bool = False
    photo_model: str = "claude-sonnet-5-6"
    helper_model: str = "claude-sonnet-5-6"
    small_model: str = "claude-haiku-5-5"  # for easy questions
    # Without the pooler: for migrations, and for the scheduler's lock
    direct_database_url: str | None = None
    # Connections per process. Processes x this must stay under what Postgres allows
    db_pool_size: int = Field(default=10, ge=3)
    # Left out: no cache and no rate limits, and everything else still works
    redis_url: str | None = None
    # Photos go to this S3 bucket, or to the folder when there is none
    photo_bucket: str | None = None
    photo_folder: str = ".photos"
    session_cookie_secure: bool = True
    # "Sign in with Google" and Google Calendar. Left out: the buttons aren't shown
    google_client_id: str | None = None
    google_client_secret: SecretStr | None = None
    google_redirect_uri: str | None = None  # https://.../auth/google/callback
    # Encrypts Google's tokens. Two keys with a comma: the new one first
    token_key: SecretStr | None = None
    # Signs reminders. Make one with python -m questbank.push_keys
    vapid_private_key: SecretStr | None = None
    # Left out: emails are printed in the log instead of sent
    mail_from: str | None = None
    web_origins: list[str] = ["http://localhost:5173"]

    @property
    def web_url(self) -> str:
        """Where links in emails lead: the first allowed origin."""
        return self.web_origins[0]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
