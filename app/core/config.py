from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, field_validator

load_dotenv()

class Settings(BaseModel):
    app_env: str = os.getenv("APP_ENV", "dev")
    secret_key: str = os.getenv("SECRET_KEY", "dev-secret-change-me")
    access_token_expire_minutes: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
    database_url: str = os.getenv("DATABASE_URL", "")
    file_storage_dir: str = os.getenv("FILE_STORAGE_DIR", "./local_storage")

    @field_validator("database_url")
    @classmethod
    def _require_db(cls, v: str) -> str:
        if not v:
            raise ValueError("DATABASE_URL is required (set it in .env)")
        return v

    def ensure_dirs(self) -> None:
        Path(self.file_storage_dir).mkdir(parents=True, exist_ok=True)

@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.ensure_dirs()
    return s
