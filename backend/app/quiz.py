"""Adaptive quizzes: pick the learner's weakest topic and quiz them on it,
using their own notes and past mistakes as material."""

from __future__ import annotations

from collections import defaultdict

from langchain_core.language_models import BaseChatModel
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate

from .models import GeneratedQuiz, HistoryItem, TopicStats

QUIZ_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            (
                "You write multiple-choice study quizzes. Each question has exactly 4 "
                "options and one correct answer. Give each question a short 'concept' (2-5 words, "
                "e.g. 'SQL LEFT JOIN') naming the idea it tests. Base questions on the learner's notes "
                "and target concepts they previously got wrong. Vary difficulty. "
                "Return only data in the requested format.\n{format_instructions}"
            ),
        ),
        (
            "human",
            ("Topic: {topic}\nNumber of questions: {num_questions}\n\nLearner's material and past results:\n{context}"),
        ),
    ]
)

_parser = PydanticOutputParser(pydantic_object=GeneratedQuiz)


def build_quiz_chain(llm: BaseChatModel):
    """LangChain pipeline: prompt -> chat model -> validated GeneratedQuiz object."""
    return QUIZ_PROMPT.partial(format_instructions=_parser.get_format_instructions()) | llm | _parser


def topic_stats(items: list[HistoryItem]) -> list[TopicStats]:
    by_topic: dict[str, TopicStats] = {}
    scores: dict[str, list[float]] = defaultdict(list)
    for item in items:
        key = item.topic.strip().lower()
        stats = by_topic.setdefault(key, TopicStats(topic=item.topic.strip()))
        if item.kind == "note":
            stats.notes += 1
        elif item.kind == "qa":
            stats.questions_asked += 1
        elif item.kind == "quiz_result":
            stats.quizzes_taken += 1
            if item.score is not None:
                scores[key].append(item.score)
    for key, stats in by_topic.items():
        if scores[key]:
            stats.avg_quiz_score = round(sum(scores[key]) / len(scores[key]), 3)
    return sorted(by_topic.values(), key=lambda s: s.topic.lower())


def pick_topic(items: list[HistoryItem]) -> tuple[str | None, str]:
    """Choose what to quiz next. Returns (topic, plain-English reason).

    Priority: lowest average quiz score -> studied but never quizzed -> most recent.
    """
    stats = topic_stats(items)
    if not stats:
        return None, "No study history yet."
    scored = [s for s in stats if s.avg_quiz_score is not None]
    unquizzed = [s for s in stats if s.quizzes_taken == 0]
    if scored:
        weakest = min(scored, key=lambda s: s.avg_quiz_score)
        if weakest.avg_quiz_score < 0.8 or not unquizzed:
            return weakest.topic, (
                f"Your average on {weakest.topic} is {weakest.avg_quiz_score:.0%}, your lowest topic."
            )
    if unquizzed:
        busiest = max(unquizzed, key=lambda s: s.notes + s.questions_asked)
        return busiest.topic, f"You've studied {busiest.topic} but haven't been quizzed on it yet."
    return items[0].topic, f"{items[0].topic} is what you studied most recently."
