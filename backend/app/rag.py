"""Retrieval-augmented tutor: answers questions using the learner's own history.

How it works, in plain terms:
1. Every note, past question and quiz result is turned into an embedding
   (a list of numbers that captures its meaning) when it is saved.
2. When the learner asks something, the question is embedded the same way.
3. We find the past items whose meaning is closest (cosine similarity).
4. Those items go into the prompt, so the model answers with *their* notes
   and past mistakes in mind, and cites which item it used.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from .models import HistoryItem


@dataclass
class Retrieved:
    item: HistoryItem
    score: float


def describe(item: HistoryItem) -> str:
    """Text that gets embedded and shown to the model for one history item."""
    label = {"note": "Note", "qa": "Past question", "quiz_result": "Quiz result"}[item.kind]
    return f"[{label} | topic: {item.topic}] {item.text}"


def retrieve(
    query_vec: list[float],
    items: list[HistoryItem],
    top_k: int,
    min_score: float,
) -> list[Retrieved]:
    """Return the top_k items most similar to the query, above min_score."""
    candidates = [i for i in items if i.embedding]
    if not candidates:
        return []
    matrix = np.array([i.embedding for i in candidates], dtype=np.float32)
    q = np.array(query_vec, dtype=np.float32)
    norms = np.linalg.norm(matrix, axis=1) * (np.linalg.norm(q) or 1.0)
    norms[norms == 0] = 1.0
    scores = (matrix @ q) / norms
    order = np.argsort(-scores)[:top_k]
    return [Retrieved(candidates[i], float(scores[i])) for i in order if scores[i] >= min_score]


TUTOR_SYSTEM = """You are LearnLoop, a patient study tutor.
Explain in plain language first, then add the technical detail.
You are given excerpts from THIS learner's own study history (their notes,
earlier questions, and quiz results). Use them:
- Build on what their notes already say, and use their wording where it helps.
- If a quiz result shows they got something wrong before, address that gap directly.
- When you use an excerpt, cite it inline as [1], [2], etc.
- If the excerpts are not relevant, answer from general knowledge and do not cite.
Keep answers under 250 words unless the learner asks for more."""

TUTOR_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", TUTOR_SYSTEM),
        (
            "human",
            "Learner's history excerpts:\n{context}\n\nLearner's question: {question}",
        ),
    ]
)


def format_context(retrieved: list[Retrieved]) -> str:
    if not retrieved:
        return "(no relevant history yet)"
    return "\n".join(f"[{n}] {describe(r.item)}" for n, r in enumerate(retrieved, start=1))


def build_tutor_chain(llm: BaseChatModel):
    """LangChain pipeline: prompt -> chat model -> plain text."""
    return TUTOR_PROMPT | llm | StrOutputParser()


def embed_item(embeddings: Embeddings, item: HistoryItem) -> HistoryItem:
    item.embedding = embeddings.embed_query(describe(item))
    return item
