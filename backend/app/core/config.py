"""Application configuration loaded from environment variables."""

import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    """Pydantic-like settings class loading from .env"""

    AUTH0_DOMAIN: str = os.getenv("AUTH0_DOMAIN", "")
    AUTH0_CLIENT_ID: str = os.getenv("AUTH0_CLIENT_ID", "")
    AUTH0_CLIENT_SECRET: str = os.getenv("AUTH0_CLIENT_SECRET", "")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    FRONTEND_URL: str = os.getenv("FRONTEND_URL", "http://localhost:3000")
    LANGGRAPH_PORT: int = int(os.getenv("LANGGRAPH_PORT", "54367"))

    def validate(self) -> list[str]:
        """Return list of missing required env vars."""
        missing = []
        for var in ["AUTH0_DOMAIN", "AUTH0_CLIENT_ID", "AUTH0_CLIENT_SECRET", "OPENAI_API_KEY"]:
            if not getattr(self, var):
                missing.append(var)
        return missing


settings = Settings()
