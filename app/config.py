import os
from functools import lru_cache
from typing import Optional

from dotenv import load_dotenv

load_dotenv()


class Settings:
    def __init__(self):
        self.github_token: str = os.getenv("GITHUB_TOKEN", "")
        self.resend_api_key: str = os.getenv("RESEND_API_KEY", "")
        self.host: str = os.getenv("HOST", "0.0.0.0")
        self.port: int = int(os.getenv("PORT", "8000"))
        self.cors_origins: list = [
            "http://localhost:5173",
            "http://localhost:3000",
            "http://127.0.0.1:5173",
            "http://127.0.0.1:3000",
            "http://100.121.76.21:5173",
            "http://100.121.76.21:3000",
            "https://ethanreinhart.com",
            "https://www.ethanreinhart.com",
        ]
        self.github_username: str = "ereinha3"
        self.cache_duration_minutes: int = 15

    @property
    def github_headers(self) -> dict:
        if self.github_token:
            return {"Authorization": f"Bearer {self.github_token}"}
        return {}


@lru_cache()
def get_settings() -> Settings:
    return Settings()
