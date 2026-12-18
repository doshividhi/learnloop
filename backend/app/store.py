"""Where each learner's history and quizzes are saved.

Production uses Firestore (FirestoreStore). Tests use InMemoryStore, which
behaves the same way without needing a Firebase project.

Firestore layout:
    users/{uid}/items/{item_id}      notes, tutor Q&As, quiz results (+ embeddings)
    users/{uid}/quizzes/{quiz_id}    generated quizzes, including the answer key
    users/{uid}/chats/{chat_id}      tutor conversation, one document per Q&A
"""

from __future__ import annotations

import uuid
from typing import Protocol

from .models import ChatTurn, HistoryItem, StoredQuiz


def new_id() -> str:
    return uuid.uuid4().hex[:20]


class Store(Protocol):
    def add_item(self, uid: str, item: HistoryItem) -> None: ...
    def list_items(self, uid: str, limit: int = 100) -> list[HistoryItem]: ...
    def save_quiz(self, uid: str, quiz: StoredQuiz) -> None: ...
    def get_quiz(self, uid: str, quiz_id: str) -> StoredQuiz | None: ...
    def list_quizzes(self, uid: str, limit: int = 50) -> list[StoredQuiz]: ...
    def add_chat(self, uid: str, turn: ChatTurn) -> None: ...
    def list_chats(self, uid: str, limit: int = 50) -> list[ChatTurn]: ...


class InMemoryStore:
    """Dictionary-backed store for tests and local experiments."""

    def __init__(self) -> None:
        self._items: dict[str, list[HistoryItem]] = {}
        self._quizzes: dict[str, dict[str, StoredQuiz]] = {}
        self._chats: dict[str, list[ChatTurn]] = {}

    def add_item(self, uid: str, item: HistoryItem) -> None:
        self._items.setdefault(uid, []).append(item)

    def list_items(self, uid: str, limit: int = 100) -> list[HistoryItem]:
        items = sorted(self._items.get(uid, []), key=lambda i: i.created_at, reverse=True)
        return items[:limit]

    def save_quiz(self, uid: str, quiz: StoredQuiz) -> None:
        self._quizzes.setdefault(uid, {})[quiz.id] = quiz

    def get_quiz(self, uid: str, quiz_id: str) -> StoredQuiz | None:
        return self._quizzes.get(uid, {}).get(quiz_id)

    def list_quizzes(self, uid: str, limit: int = 50) -> list[StoredQuiz]:
        quizzes = sorted(self._quizzes.get(uid, {}).values(), key=lambda q: q.created_at, reverse=True)
        return quizzes[:limit]

    def add_chat(self, uid: str, turn: ChatTurn) -> None:
        self._chats.setdefault(uid, []).append(turn)

    def list_chats(self, uid: str, limit: int = 50) -> list[ChatTurn]:
        turns = sorted(self._chats.get(uid, []), key=lambda t: t.created_at, reverse=True)
        return turns[:limit]


class FirestoreStore:
    """Firestore-backed store. Every read and write is scoped to one user's uid."""

    def __init__(self, client) -> None:  # client: google.cloud.firestore.Client
        self._db = client

    def _user(self, uid: str):
        return self._db.collection("users").document(uid)

    def add_item(self, uid: str, item: HistoryItem) -> None:
        self._user(uid).collection("items").document(item.id).set(item.model_dump())

    def list_items(self, uid: str, limit: int = 100) -> list[HistoryItem]:
        from google.cloud.firestore_v1 import Query

        docs = (
            self._user(uid).collection("items").order_by("created_at", direction=Query.DESCENDING).limit(limit).stream()
        )
        return [HistoryItem(**d.to_dict()) for d in docs]

    def save_quiz(self, uid: str, quiz: StoredQuiz) -> None:
        self._user(uid).collection("quizzes").document(quiz.id).set(quiz.model_dump())

    def get_quiz(self, uid: str, quiz_id: str) -> StoredQuiz | None:
        snap = self._user(uid).collection("quizzes").document(quiz_id).get()
        return StoredQuiz(**snap.to_dict()) if snap.exists else None

    def list_quizzes(self, uid: str, limit: int = 50) -> list[StoredQuiz]:
        from google.cloud.firestore_v1 import Query

        docs = (
            self._user(uid)
            .collection("quizzes")
            .order_by("created_at", direction=Query.DESCENDING)
            .limit(limit)
            .stream()
        )
        return [StoredQuiz(**d.to_dict()) for d in docs]

    def add_chat(self, uid: str, turn: ChatTurn) -> None:
        self._user(uid).collection("chats").document(turn.id).set(turn.model_dump())

    def list_chats(self, uid: str, limit: int = 50) -> list[ChatTurn]:
        from google.cloud.firestore_v1 import Query

        docs = (
            self._user(uid).collection("chats").order_by("created_at", direction=Query.DESCENDING).limit(limit).stream()
        )
        return [ChatTurn(**d.to_dict()) for d in docs]
