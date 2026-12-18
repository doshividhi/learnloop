"""Test setup: swap real Firebase/Gemini for fast, offline fakes."""

import json
import re

import pytest
from fastapi.testclient import TestClient
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from app.deps import get_embeddings, get_llm, get_store, get_uid, get_video_search
from app.main import app
from app.store import InMemoryStore

VOCAB = [
    "gradient",
    "descent",
    "learning",
    "rate",
    "loss",
    "neural",
    "network",
    "sql",
    "join",
    "table",
    "query",
    "photosynthesis",
    "chlorophyll",
    "light",
]


class KeywordEmbeddings(Embeddings):
    """Bag-of-words embeddings: texts sharing words get similar vectors.
    Predictable, so retrieval tests can assert exactly what comes back."""

    def _vec(self, text: str) -> list[float]:
        words = re.findall(r"[a-z]+", text.lower())
        return [float(words.count(w)) for w in VOCAB]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]


def quiz_json(n: int = 3, answer: int = 1) -> str:
    return json.dumps(
        {
            "questions": [
                {
                    "question": f"Question {i + 1}?",
                    "options": ["A", "B", "C", "D"],
                    "answer_index": answer,
                    "explanation": f"Because of reason {i + 1}.",
                    "concept": f"Concept {i + 1}",
                }
                for i in range(n)
            ]
        }
    )


@pytest.fixture
def store():
    return InMemoryStore()


@pytest.fixture
def llm_responses():
    """Tests append the replies the fake model should give, in order."""
    return []


@pytest.fixture
def client(store, llm_responses):
    app.dependency_overrides[get_uid] = lambda: "user-1"
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_embeddings] = lambda: KeywordEmbeddings()
    app.dependency_overrides[get_llm] = lambda: FakeListChatModel(responses=llm_responses or ["ok"])
    app.dependency_overrides[get_video_search] = lambda: None
    yield TestClient(app)
    app.dependency_overrides.clear()
