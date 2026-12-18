"""Shared dependencies: auth, database, LLM (Gemini) and embeddings.

Each is a FastAPI dependency, so tests can swap in fakes with
app.dependency_overrides without touching real Firebase or Gemini.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel

from .config import settings
from .store import FirestoreStore, Store
from .videos import VideoSearch, youtube_fetch

_bearer = HTTPBearer(auto_error=False)


@lru_cache
def _firebase_app():
    import firebase_admin

    # Uses GOOGLE_APPLICATION_CREDENTIALS (a service-account JSON file).
    return firebase_admin.initialize_app()


def get_uid(creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]) -> str:
    """Verify the Firebase ID token the React app sends, and return the user's uid."""
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing sign-in token.")
    from firebase_admin import auth

    try:
        decoded = auth.verify_id_token(creds.credentials, app=_firebase_app())
    except Exception as exc:  # expired, revoked, malformed, wrong project
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid sign-in token.") from exc
    return decoded["uid"]


@lru_cache
def get_store() -> Store:
    from firebase_admin import firestore

    return FirestoreStore(firestore.client(app=_firebase_app()))


@lru_cache
def get_llm() -> BaseChatModel:
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(model=settings.chat_model, temperature=0.3, google_api_key=settings.google_api_key)


@lru_cache
def get_video_search() -> VideoSearch | None:
    """None when no YouTube key is set: the app still works, just without videos."""
    if not settings.youtube_api_key:
        return None
    return VideoSearch(youtube_fetch(settings.youtube_api_key))


@lru_cache
def get_embeddings() -> Embeddings:
    from langchain_google_genai import GoogleGenerativeAIEmbeddings

    return GoogleGenerativeAIEmbeddings(model=settings.embedding_model, google_api_key=settings.google_api_key)
