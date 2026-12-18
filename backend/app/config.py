"""Application configuration and startup secret validation for SENTINEL OS."""

from functools import lru_cache
import hashlib
from pathlib import Path
import secrets
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent

# SHA-256 digests of known weak/legacy default tokens so they are rejected without storing literals.
FORBIDDEN_WEAK_TOKEN_HASHES: frozenset[str] = frozenset(
    {
        "36e23f7fc577c07a2512ea9e8e5d724e2de36168c55bd52ddc9d4c9ad9240925",  # legacy dev default
        "8c6976e5b5410415bde908bd4dee15dfb167a9c873fc4bb8a81f6f2ab448a918",  # admin
        "5e884898da28047151d0e56f8dc6292773603d0d6aabbdd62a11ef721d1542d8",  # password
        "2bb80d537b1da3e38bd30361aa855686bde0eacd7162fef6a25fe97bf527a25b",  # secret
        "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",  # test
        "37a8eec1ce19687d132fe29051dca629d164e2c4958ba141d5f4133a33f0688f",  # default
        "3c469e9d6c5875d37a43f353d4f88e61fcf812c66eee3457465a40b0da4153e0",  # token
        "8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92",  # 123456
        "a665a45920422f9d417e4867efdc4fb8a04a1f3fff1fa07e998e86f7f7a27ae3",  # 123
        "c775e7b757ede630cd0aa1113bd102661ab38829ca52a6422ab782862f268646",  # 1234567890
        "057ba03d6c44104863dc7361fe4578965d1887360f90a0895882e58a6248fc86",  # changeme
    }
)


def is_forbidden_weak_token(value: str) -> bool:
    """Return True if value matches any known default or weak token."""
    cleaned = value.strip()
    if not cleaned:
        return False
    digest = hashlib.sha256(cleaned.lower().encode("utf-8")).hexdigest()
    return digest in FORBIDDEN_WEAK_TOKEN_HASHES


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    sentinel_app_name: str = "SENTINEL OS"
    sentinel_env: str = "development"  # development | test | production
    sentinel_admin_token: str = ""
    sentinel_audit_hmac_key: str = ""
    sentinel_db_path: str = str(BASE_DIR / "sentinel_os.db")
    sentinel_audit_checkpoint_path: str = ""
    sentinel_workspace_dir: str = str(BASE_DIR / "sentinel_workspace")
    sentinel_approval_ttl_seconds: int = 300
    sentinel_rate_limit_per_minute: int = 120
    sentinel_cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # LLM / Gemini configuration (backend-only)
    gemini_api_key: str = ""
    google_api_key: str = ""
    sentinel_llm_model: str = "gemini-3.5-flash-lite"
    sentinel_llm_timeout_seconds: float = 30.0
    sentinel_llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta"

    def resolved_gemini_key(self) -> str:
        """Return configured Gemini API key (supports GEMINI_API_KEY or GOOGLE_API_KEY)."""
        return (self.gemini_api_key or self.google_api_key).strip()

    def resolved_checkpoint_path(self) -> Path:
        """Return path for external tamper-detection audit checkpoint file."""
        if self.sentinel_audit_checkpoint_path:
            return Path(self.sentinel_audit_checkpoint_path)
        return Path(f"{self.sentinel_db_path}.checkpoint.jsonl")


_runtime_admin_token: str = ""
_runtime_hmac_key: str = ""


def _read_or_create_dev_secret(filename: str) -> str:
    """Persist a randomly generated local dev secret in a gitignored file."""
    secret_path = BASE_DIR / filename
    if secret_path.exists():
        existing = secret_path.read_text(encoding="utf-8").strip()
        if len(existing) >= 24 and not is_forbidden_weak_token(existing):
            return existing
    generated = secrets.token_urlsafe(32)
    secret_path.write_text(generated, encoding="utf-8")
    return generated


def validate_security_config() -> tuple[str, str]:
    """Validate required credentials at startup and fail securely in production."""
    global _runtime_admin_token, _runtime_hmac_key
    settings = get_settings()
    env_mode = settings.sentinel_env.strip().lower()

    admin_token = settings.sentinel_admin_token.strip()
    hmac_key = settings.sentinel_audit_hmac_key.strip()

    if is_forbidden_weak_token(admin_token):
        raise RuntimeError(
            "Insecure or known-default SENTINEL_ADMIN_TOKEN detected. "
            "Provide a cryptographically random token (>=24 chars)."
        )

    if hmac_key and is_forbidden_weak_token(hmac_key):
        raise RuntimeError("Insecure or known-default SENTINEL_AUDIT_HMAC_KEY detected.")

    if env_mode == "production":
        if len(admin_token) < 24:
            raise RuntimeError(
                "SENTINEL_ENV=production requires SENTINEL_ADMIN_TOKEN (>=24 characters)."
            )
        if len(hmac_key) < 24:
            raise RuntimeError(
                "SENTINEL_ENV=production requires SENTINEL_AUDIT_HMAC_KEY (>=24 characters)."
            )
        _runtime_admin_token = admin_token
        _runtime_hmac_key = hmac_key
    else:
        if admin_token:
            _runtime_admin_token = admin_token
        elif env_mode == "development":
            _runtime_admin_token = _read_or_create_dev_secret(".sentinel_dev_token")
        else:
            _runtime_admin_token = secrets.token_urlsafe(32)

        if hmac_key:
            _runtime_hmac_key = hmac_key
        elif env_mode == "development":
            _runtime_hmac_key = _read_or_create_dev_secret(".sentinel_dev_hmac_key")
        else:
            _runtime_hmac_key = secrets.token_urlsafe(32)

    return _runtime_admin_token, _runtime_hmac_key


def get_effective_admin_token() -> str:
    """Return validated runtime administrator token."""
    if not _runtime_admin_token:
        validate_security_config()
    return _runtime_admin_token


def get_effective_hmac_key() -> str:
    """Return validated runtime audit HMAC key."""
    if not _runtime_hmac_key:
        validate_security_config()
    return _runtime_hmac_key


def reset_runtime_secrets() -> None:
    """Reset cached runtime secrets (used by test fixtures)."""
    global _runtime_admin_token, _runtime_hmac_key
    _runtime_admin_token = ""
    _runtime_hmac_key = ""


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
