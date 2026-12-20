"""Runtime settings, read from environment variables."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    version: str
    environment: str
    log_level: str

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            version=os.environ.get("APP_VERSION", "dev"),
            environment=os.environ.get("APP_ENV", "local"),
            log_level=os.environ.get("LOG_LEVEL", "INFO").upper(),
        )
