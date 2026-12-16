"""Configuration loader for БРИЗ API and SMTP settings."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_dotenv(env_path: Path | None = None) -> None:
    """Load key=value pairs from .env without overriding existing environment vars."""
    path = env_path or (PROJECT_ROOT / ".env")
    if not path.is_file():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class BrizConfig:
    """Connection settings for БРИЗ."""

    base_url: str
    username: str
    password: str
    ssl_verify: bool = True

    @classmethod
    def from_env(cls) -> "BrizConfig":
        load_dotenv()
        base_url = os.environ.get("BRIZ_BASE_URL", "https://briz.burworld.ru").strip().rstrip("/")
        username = os.environ.get("BRIZ_USERNAME", "").strip()
        password = os.environ.get("BRIZ_PASSWORD", "")
        ssl_verify = _parse_bool(os.environ.get("BRIZ_SSL_VERIFY"), default=True)
        if not username or not password:
            raise ValueError("BRIZ_USERNAME и BRIZ_PASSWORD должны быть заданы в .env или переменных окружения.")
        return cls(
            base_url=base_url,
            username=username,
            password=password,
            ssl_verify=ssl_verify,
        )


@dataclass(frozen=True)
class SmtpConfig:
    """Connection settings for direct SMTP delivery."""

    host: str
    port: int
    username: str
    password: str
    mail_from: str
    use_tls: bool = True
    use_ssl: bool = False

    @classmethod
    def from_env(cls) -> "SmtpConfig":
        load_dotenv()
        host = os.environ.get("SMTP_HOST", "").strip()
        port_raw = os.environ.get("SMTP_PORT", "587").strip() or "587"
        username = os.environ.get("SMTP_USER", "").strip()
        password = os.environ.get("SMTP_PASSWORD", "")
        mail_from = os.environ.get("SMTP_FROM", "").strip() or username
        use_tls = _parse_bool(os.environ.get("SMTP_USE_TLS"), default=True)
        use_ssl = _parse_bool(os.environ.get("SMTP_USE_SSL"), default=False)
        if not host or not mail_from:
            raise ValueError("Для отправки почты должны быть заданы SMTP_HOST и SMTP_FROM/SMTP_USER.")
        return cls(
            host=host,
            port=int(port_raw),
            username=username,
            password=password,
            mail_from=mail_from,
            use_tls=use_tls,
            use_ssl=use_ssl,
        )
