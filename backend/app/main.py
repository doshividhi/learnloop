"""LearnLoop API.

Routes (all except /health need a Firebase sign-in token):
    POST /notes                 save a study note
    GET  /history               the learner's recent activity
    POST /tutor/ask             ask the tutor; answer is grounded in your own history
    GET  /tutor/chat            your saved tutor conversation, oldest first
    POST /quiz                  generate an adaptive quiz (weakest topic by default)
    POST /quiz/{quiz_id}/submit grade a quiz and record the result
    GET  /quizzes               your finished quizzes, newest first
    GET  /quizzes/{quiz_id}     review one finished quiz
    POST /quizzes/{quiz_id}/retake  take a finished quiz again (options shuffled)
    GET  /progress              per-topic stats and the weakest topic
    GET  /videos?concept=...    YouTube explainers for a concept (optional feature)
"""

from __future__ import annotations

import logging
import random
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from langchain_core.embeddings import Embeddings
from langchain_core.exceptions import OutputParserException
from langchain_core.language_models import BaseChatModel

from .config import settings
from .deps import get_embeddings, get_llm, get_store, get_uid, get_video_search
from .models import (
    AskIn,
    AskOut,
    ChatTurn,
    HistoryItem,
    NoteIn,
    ProgressOut,
    PublicItem,
    QuestionResult,
    QuizIn,
    QuizOut,
    QuizQuestion,
    QuizQuestionOut,
    QuizReview,
    QuizSummary,
    Source,
    StoredQuiz,
    SubmitIn,
    SubmitOut,
    Video,
    utcnow,
)
from .quiz import build_quiz_chain, pick_topic, topic_stats
from .rag import build_tutor_chain, embed_item, format_context, retrieve
from .store import Store, new_id
from .videos import VideoSearch, VideoSearchError

# Typed shortcuts so every route declares what it needs in one word.
Uid = Annotated[str, Depends(get_uid)]
DB = Annotated[Store, Depends(get_store)]
LLM = Annotated[BaseChatModel, Depends(get_llm)]
Emb = Annotated[Embeddings, Depends(get_embeddings)]
Videos = Annotated[VideoSearch | None, Depends(get_video_search)]

log = logging.getLogger("learnloop")

app = FastAPI(title="LearnLoop API", version="1.0.0")
RATE_LIMIT_MARKERS = ("429", "resource_exhausted", "resource exhausted", "quota", "rate limit")


@app.middleware("http")
async def ai_errors(request, call_next):
    """Turn model-provider failures into clear messages instead of a bare 500.
    Registered before CORS so error responses still carry CORS headers."""
    try:
        return await call_next(request)
    except Exception as exc:
        if any(m in str(exc).lower() for m in RATE_LIMIT_MARKERS):
            log.warning("AI rate limit hit: %s", exc)
            return JSONResponse(
                status_code=429,
                content={"detail": "The free AI quota is used up for the moment. Wait a minute and try again."},
            )
        log.exception("Unhandled error")
        return JSONResponse(status_code=500, content={"detail": "Something went wrong. Please try again."})


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    # Any localhost port is fine in development (Vite may pick 5174, 5175...).
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/notes", response_model=PublicItem, status_code=status.HTTP_201_CREATED)
def add_note(
    body: NoteIn,
    uid: Uid,
    store: DB,
    emb: Emb,
):
    item = embed_item(emb, HistoryItem(id=new_id(), kind="note", topic=body.topic.strip(), text=body.text.strip()))
    store.add_item(uid, item)
    return PublicItem.from_item(item)


@app.get("/history", response_model=list[PublicItem])
def history(uid: Uid, store: DB, limit: int = 50):
    limit = max(1, min(limit, 200))
    return [PublicItem.from_item(i) for i in store.list_items(uid, limit)]


@app.post("/tutor/ask", response_model=AskOut)
def ask(
    body: AskIn,
    uid: Uid,
    store: DB,
    llm: LLM,
    emb: Emb,
):
    question = body.question.strip()
    query_vec = emb.embed_query(question)
    past = store.list_items(uid, settings.max_history)
    hits = retrieve(query_vec, past, settings.top_k, settings.min_score)

    answer = build_tutor_chain(llm).invoke({"context": format_context(hits), "question": question})

    # Save this Q&A so future answers can build on it.
    topic = (body.topic or (hits[0].item.topic if hits else "General")).strip()
    qa = HistoryItem(
        id=new_id(),
        kind="qa",
        topic=topic,
        text=f"Q: {question}\nA: {answer[:600]}",
        embedding=query_vec,
    )
    store.add_item(uid, qa)

    sources = [
        Source(id=h.item.id, kind=h.item.kind, topic=h.item.topic, snippet=h.item.text[:160], score=round(h.score, 3))
        for h in hits
    ]
    # Save the full exchange so the chat is still there after a refresh.
    store.add_chat(uid, ChatTurn(id=new_id(), question=question, answer=answer, sources=sources, grounded=bool(hits)))
    return AskOut(answer=answer, sources=sources, grounded=bool(hits))


@app.get("/tutor/chat", response_model=list[ChatTurn])
def tutor_chat(uid: Uid, store: DB, limit: int = 50):
    """The most recent tutor messages, oldest first, ready to show as a chat."""
    limit = max(1, min(limit, 100))
    return list(reversed(store.list_chats(uid, limit)))


@app.post("/quiz", response_model=QuizOut)
def make_quiz(
    body: QuizIn,
    uid: Uid,
    store: DB,
    llm: LLM,
    emb: Emb,
):
    past = store.list_items(uid, settings.max_history)
    if body.topic:
        topic, reason = body.topic.strip(), "You picked this topic."
    else:
        topic, reason = pick_topic(past)
        if topic is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Add a note or ask the tutor something first.")

    hits = retrieve(emb.embed_query(f"Key concepts and mistakes in {topic}"), past, top_k=8, min_score=0.0)
    on_topic = [h for h in hits if h.item.topic.lower() == topic.lower()] or hits

    try:
        generated = build_quiz_chain(llm).invoke(
            {"topic": topic, "num_questions": body.num_questions, "context": format_context(on_topic)}
        )
    except OutputParserException as exc:
        log.warning("Quiz output could not be parsed: %s", exc)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "The model returned a malformed quiz. Try again.") from exc

    questions = generated.questions[: body.num_questions]
    quiz = StoredQuiz(id=new_id(), topic=topic, questions=questions)
    store.save_quiz(uid, quiz)
    return QuizOut(
        quiz_id=quiz.id,
        topic=topic,
        reason=reason,
        questions=[QuizQuestionOut(question=q.question, options=q.options) for q in questions],
    )


def grade(quiz: StoredQuiz, answers: list[int]) -> SubmitOut:
    """Mark each answer against the stored key. Used on submit and when reviewing."""
    results = [
        QuestionResult(
            question=q.question,
            your_answer=a,
            correct_answer=q.answer_index,
            correct=a == q.answer_index,
            explanation=q.explanation,
            concept=q.concept,
        )
        for q, a in zip(quiz.questions, answers)
    ]
    correct = sum(r.correct for r in results)
    # Unique concepts behind the wrong answers, in order. Fall back to the topic.
    missed_concepts = list(dict.fromkeys((r.concept or quiz.topic) for r in results if not r.correct))
    return SubmitOut(
        score=round(correct / len(results), 3),
        correct=correct,
        total=len(results),
        results=results,
        missed_concepts=missed_concepts,
    )


@app.post("/quiz/{quiz_id}/submit", response_model=SubmitOut)
def submit_quiz(
    quiz_id: str,
    body: SubmitIn,
    uid: Uid,
    store: DB,
    emb: Emb,
):
    quiz = store.get_quiz(uid, quiz_id)
    if quiz is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Quiz not found.")
    if quiz.submitted:
        raise HTTPException(status.HTTP_409_CONFLICT, "This quiz was already submitted.")
    if len(body.answers) != len(quiz.questions):
        raise HTTPException(422, "Answer every question.")
    if any(a not in range(4) for a in body.answers):
        raise HTTPException(422, "Each answer must be 0, 1, 2 or 3.")

    result = grade(quiz, body.answers)
    results, correct, score = result.results, result.correct, result.score

    # Keep the answers with the quiz so it can be reviewed later.
    quiz.submitted = True
    quiz.answers = body.answers
    quiz.score = score
    quiz.submitted_at = utcnow()
    store.save_quiz(uid, quiz)

    # Record what they missed, so the tutor and future quizzes can target it.
    missed = [r.question for r in results if not r.correct]
    summary = f"Scored {correct}/{len(results)} on {quiz.topic}."
    if missed:
        summary += " Missed: " + " | ".join(m[:120] for m in missed)
    store.add_item(
        uid, embed_item(emb, HistoryItem(id=new_id(), kind="quiz_result", topic=quiz.topic, text=summary, score=score))
    )

    return result


@app.get("/quizzes", response_model=list[QuizSummary])
def quiz_history(uid: Uid, store: DB, limit: int = 20):
    """Finished quizzes, newest first. Unfinished ones are left out."""
    limit = max(1, min(limit, 50))
    finished = [q for q in store.list_quizzes(uid, 50) if q.submitted and q.answers is not None]
    return [
        QuizSummary(
            quiz_id=q.id,
            topic=q.topic,
            submitted_at=q.submitted_at or q.created_at,
            correct=sum(a == qq.answer_index for qq, a in zip(q.questions, q.answers)),
            total=len(q.questions),
            score=round(q.score or 0.0, 3),
        )
        for q in finished[:limit]
    ]


@app.get("/quizzes/{quiz_id}", response_model=QuizReview)
def quiz_review(quiz_id: str, uid: Uid, store: DB):
    quiz = store.get_quiz(uid, quiz_id)
    if quiz is None or not quiz.submitted or quiz.answers is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Finished quiz not found.")
    return QuizReview(
        quiz_id=quiz.id,
        topic=quiz.topic,
        submitted_at=quiz.submitted_at or quiz.created_at,
        questions=[QuizQuestionOut(question=q.question, options=q.options) for q in quiz.questions],
        result=grade(quiz, quiz.answers),
    )


def shuffled(q: QuizQuestion) -> QuizQuestion:
    """Same question with the options in a new order, so the answer isn't remembered by letter."""
    order = random.sample(range(len(q.options)), len(q.options))
    return q.model_copy(update={"options": [q.options[i] for i in order], "answer_index": order.index(q.answer_index)})


@app.post("/quizzes/{quiz_id}/retake", response_model=QuizOut)
def retake_quiz(quiz_id: str, uid: Uid, store: DB):
    """Start a fresh copy of a finished quiz. It is graded and saved like any new quiz."""
    old = store.get_quiz(uid, quiz_id)
    if old is None or not old.submitted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Finished quiz not found.")
    questions = [shuffled(q) for q in old.questions]
    quiz = StoredQuiz(id=new_id(), topic=old.topic, questions=questions)
    store.save_quiz(uid, quiz)
    last = f" You scored {round((old.score or 0) * 100)}% last time." if old.score is not None else ""
    return QuizOut(
        quiz_id=quiz.id,
        topic=quiz.topic,
        reason=f"Retake of an earlier quiz.{last}",
        questions=[QuizQuestionOut(question=q.question, options=q.options) for q in questions],
    )


@app.get("/progress", response_model=ProgressOut)
def progress(uid: Uid, store: DB):
    items = store.list_items(uid, settings.max_history)
    stats = topic_stats(items)
    scored = [s for s in stats if s.avg_quiz_score is not None]
    weakest = min(scored, key=lambda s: s.avg_quiz_score).topic if scored else None
    return ProgressOut(topics=stats, weakest_topic=weakest)


@app.get("/videos", response_model=list[Video])
def videos(uid: Uid, search: Videos, concept: str, limit: int = 3):
    """Short YouTube explainers for a concept. 503 if the feature isn't set up."""
    if search is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Video suggestions aren't set up.")
    concept = concept.strip()[:80]
    if not concept:
        raise HTTPException(422, "Give a concept to search for.")
    try:
        return search.search(concept, max(1, min(limit, 5)))
    except VideoSearchError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
