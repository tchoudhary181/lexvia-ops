from typing import Optional
from pydantic_settings import BaseSettings

# Default for this app (PostgreSQL only)
_DEFAULT_DATABASE_URL = "postgresql://lexvia:lexvia@localhost:5432/lexvia_ops"


class Settings(BaseSettings):
    app_name: str = "Lexvia Ops Management"
    debug: bool = False
    database_url: str = _DEFAULT_DATABASE_URL
    secret_key: str = "change-me-in-production-lexvia-secret"
    api_prefix: str = "/api/v1"
    # Optional: Cron/email intake (set to enable POST /intake/run-email)
    imap_host: Optional[str] = None
    imap_user: Optional[str] = None
    imap_password: Optional[str] = None
    imap_folder: str = "INBOX"
    imap_use_ssl: bool = True

    class Config:
        env_file = ".env"

    @property
    def effective_database_url(self) -> str:
        """Use PostgreSQL only; ignore any MySQL DATABASE_URL from environment."""
        url = self.database_url or _DEFAULT_DATABASE_URL
        if "mysql" in url.lower():
            return _DEFAULT_DATABASE_URL
        return url


settings = Settings()
# Ensure DB is always PostgreSQL (env can override .env with MySQL from another project)
if "mysql" in settings.database_url.lower():
    settings.database_url = _DEFAULT_DATABASE_URL
