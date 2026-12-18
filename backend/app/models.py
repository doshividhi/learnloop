"""Request/response schemas and the shapes stored in the database."""

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

ItemKind = Literal["note", "qa", "quiz_result"]


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class HistoryItem(BaseModel):
    """One thing the learner did: a note, a tutor Q&A, or a quiz result."""

    id: str
    kind: ItemKind
    topic: str
    text: str
    created_at: datetime = Field(default_factory=utcnow)
    embedding: list[float] | None = None
    score: float | None = None  # only for quiz results (0.0 to 1.0)


class PublicItem(BaseModel):
    """A history item as sent to the browser (no embedding vector)."""

    id: str
    kind: ItemKind
    topic: str
    text: str
    created_at: datetime
    score: float | None = None

    @classmethod
    def from_item(cls, item: HistoryItem) -> "PublicItem":
        return cls(**item.model_dump(exclude={"embedding"}))


# ---------- Notes ----------
class NoteIn(BaseModel):
    topic: str = Field(min_length=1, max_length=80)
    text: str = Field(min_length=1, max_length=5000)


# ---------- Tutor ----------
class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    topic: str | None = Field(default=None, max_length=80)


class Source(BaseModel):
    id: str
    kind: ItemKind
    topic: str
    snippet: str
    score: float


class AskOut(BaseModel):
    answer: str
    sources: list[Source]
    grounded: bool  # True when the answer used the learner's own history


class ChatTurn(BaseModel):
    """One saved question and answer, so the tutor chat survives a refresh."""

    id: str
    question: str
    answer: str
    sources: list[Source] = []
    grounded: bool = False
    created_at: datetime = Field(default_factory=utcnow)


# ---------- Quiz ----------
class QuizQuestion(BaseModel):
    question: str
    options: list[str] = Field(min_length=4, max_length=4)
    answer_index: int = Field(ge=0, le=3)
    explanation: str
    # The idea being tested, in 2-5 words (e.g. "SQL LEFT JOIN"). Used to find videos.
    concept: str = ""


class GeneratedQuiz(BaseModel):
    """What the LLM must return when writing a quiz."""

    questions: list[QuizQuestion]


class QuizIn(BaseModel):
    topic: str | None = Field(default=None, max_length=80)
    num_questions: int = Field(default=5, ge=1, le=10)


class QuizQuestionOut(BaseModel):
    question: str
    options: list[str]


class QuizOut(BaseModel):
    quiz_id: str
    topic: str
    reason: str  # why this topic was chosen
    questions: list[QuizQuestionOut]


class StoredQuiz(BaseModel):
    id: str
    topic: str
    questions: list[QuizQuestion]
    created_at: datetime = Field(default_factory=utcnow)
    submitted: bool = False
    # Filled in when the quiz is submitted, so it can be reviewed later.
    answers: list[int] | None = None
    score: float | None = None
    submitted_at: datetime | None = None


class SubmitIn(BaseModel):
    answers: list[int]


class QuestionResult(BaseModel):
    question: str
    your_answer: int
    correct_answer: int
    correct: bool
    explanation: str
    concept: str = ""


class SubmitOut(BaseModel):
    score: float
    correct: int
    total: int
    results: list[QuestionResult]
    missed_concepts: list[str] = []  # what to study next (and find videos for)


class QuizSummary(BaseModel):
    """One row in the quiz history list."""

    quiz_id: str
    topic: str
    submitted_at: datetime
    correct: int
    total: int
    score: float


class QuizReview(BaseModel):
    """A finished quiz, with every question, your answer and the explanation."""

    quiz_id: str
    topic: str
    submitted_at: datetime
    questions: list[QuizQuestionOut]
    result: SubmitOut


# ---------- Videos ----------
class Video(BaseModel):
    video_id: str
    title: str
    channel: str
    thumbnail: str
    url: str


# ---------- Progress ----------
class TopicStats(BaseModel):
    topic: str
    notes: int = 0
    questions_asked: int = 0
    quizzes_taken: int = 0
    avg_quiz_score: float | None = None


class ProgressOut(BaseModel):
    topics: list[TopicStats]
    weakest_topic: str | None
