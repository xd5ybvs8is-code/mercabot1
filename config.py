import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "state.db"


@dataclass(frozen=True, slots=True)
class Settings:
    telegram_token: str
    check_interval: int
    max_price: int | None
    db_path: Path

    def is_price_allowed(self, price: int) -> bool:
        if self.max_price is None:
            return True
        return price <= self.max_price


def _parse_max_price(raw: str | None) -> int | None:
    if raw is None or raw.strip() == "":
        return None
    return int(raw)


def _parse_check_interval(raw: str | None) -> int:
    if raw is None or raw.strip() == "":
        return 60
    interval = int(raw)
    if interval <= 0:
        raise ValueError("CHECK_INTERVAL must be a positive integer")
    return interval


def load_settings(env_path: Path | None = None) -> Settings:
    load_dotenv(env_path or BASE_DIR / ".env")

    telegram_token = os.getenv("TELEGRAM_TOKEN", "").strip()

    if not telegram_token:
        raise ValueError("Missing required environment variable: TELEGRAM_TOKEN")

    return Settings(
        telegram_token=telegram_token,
        check_interval=_parse_check_interval(os.getenv("CHECK_INTERVAL")),
        max_price=_parse_max_price(os.getenv("MAX_PRICE")),
        db_path=DEFAULT_DB_PATH,
    )