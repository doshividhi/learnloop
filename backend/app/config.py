"""App settings, read from environment variables (or a .env file)."""

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    google_api_key: str = field(default_factory=lambda: os.getenv("GOOGLE_API_KEY", ""))
    # Optional. Without it the app works; it just doesn't suggest videos.
    youtube_api_key: str = field(default_factory=lambda: os.getenv("YOUTUBE_API_KEY", ""))
    chat_model: str = field(default_factory=lambda: os.getenv("CHAT_MODEL", "gemini-3.5-flash-lite"))
    embedding_model: str = field(default_factory=lambda: os.getenv("EMBEDDING_MODEL", "gemini-embedding-001"))
    # Comma-separated list of origins allowed to call the API (the React app).
    cors_origins: list[str] = field(
        default_factory=lambda: [
            o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()
        ]
    )
    # How many past items the tutor pulls in as context for each answer.
    top_k: int = field(default_factory=lambda: int(os.getenv("RAG_TOP_K", "4")))
    # Items scoring below this similarity are treated as "not relevant".
    min_score: float = field(default_factory=lambda: float(os.getenv("RAG_MIN_SCORE", "0.25")))
    # Cap on how many recent items are searched per user.
    max_history: int = field(default_factory=lambda: int(os.getenv("RAG_MAX_HISTORY", "500")))


settings = Settings()
