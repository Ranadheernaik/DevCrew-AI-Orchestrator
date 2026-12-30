from __future__ import annotations

import os
from dataclasses import dataclass


def _load_dotenv_if_present() -> None:
    """Tiny .env loader so we don't need a python-dotenv dependency."""
    path = os.path.join(os.getcwd(), ".env")
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key, value = key.strip(), value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)


_load_dotenv_if_present()


@dataclass(frozen=True)
class Settings:
    api_key: str | None = os.environ.get("ANTHROPIC_API_KEY")
    model: str = os.environ.get("DEVCREW_MODEL", "claude-sonnet-5")
    max_review_rounds: int = int(os.environ.get("DEVCREW_MAX_REVIEW_ROUNDS", "3"))
    max_tokens: int = int(os.environ.get("DEVCREW_MAX_TOKENS", "16000"))
    workdir: str = os.environ.get("DEVCREW_WORKDIR", ".devcrew_workspace")


settings = Settings()


def require_api_key() -> str:
    if not settings.api_key:
        raise RuntimeError(
            "ANTHROPIC_API_KEY is not set. Export it, or put it in a .env file "
            "(see .env.example)."
        )
    return settings.api_key
