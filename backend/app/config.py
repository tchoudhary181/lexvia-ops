from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings

# Default: MySQL (use DATABASE_URL in .env to override)
_DEFAULT_DATABASE_URL = "mysql+pymysql://lexvia:lexvia@localhost:3306/lexvia_ops"


def _database_url_from_env_file() -> Optional[str]:
    """Read DATABASE_URL from .env file so file wins over system env var."""
    for base in (Path(__file__).resolve().parent.parent, Path.cwd()):
        env_file = base / ".env"
        if env_file.exists():
            try:
                for line in env_file.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if line.startswith("DATABASE_URL="):
                        return line.split("=", 1)[1].strip().strip('"').strip("'")
            except Exception:
                pass
    return None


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
        """Return database URL, normalizing mysql:// to mysql+pymysql:// if needed."""
        url = self.database_url or _DEFAULT_DATABASE_URL
        if url.lower().startswith("mysql://"):
            return "mysql+pymysql://" + url[9:]
        return url


settings = Settings()
# Prefer .env file over system DATABASE_URL (so backend/.env always wins)
_env_file_url = _database_url_from_env_file()
if _env_file_url is not None:
    settings.database_url = _env_file_url
# Use effective URL so mysql:// gets pymysql driver
settings.database_url = settings.effective_database_url
