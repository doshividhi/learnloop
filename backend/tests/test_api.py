from app.deps import get_store
from app.main import app
from tests.conftest import quiz_json


def add_note(client, topic, text):
    r = client.post("/notes", json={"topic": topic, "text": text})
    assert r.status_code == 201
    return r.json()


def test_health_needs_no_auth(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_requires_sign_in():
    from fastapi.testclient import TestClient

    app.dependency_overrides[get_store] = lambda: None
    try:
        r = TestClient(app).get("/history")
        assert r.status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_note_is_saved_and_listed(client):
    note = add_note(client, "Machine Learning", "Gradient descent lowers the loss step by step.")
    assert "embedding" not in note
    history = client.get("/history").json()
    assert [h["id"] for h in history] == [note["id"]]


def test_tutor_uses_own_notes(client, llm_responses):
    add_note(client, "Machine Learning", "Gradient descent: learning rate controls step size on the loss.")
    add_note(client, "Databases", "A SQL join combines rows from two tables.")
    llm_responses.append("Your note says the learning rate sets the step size [1].")

    r = client.post("/tutor/ask", json={"question": "Why does the learning rate matter in gradient descent?"})
    body = r.json()
    assert r.status_code == 200
    assert body["grounded"] is True
    assert body["sources"][0]["topic"] == "Machine Learning"
    assert all(s["topic"] != "Databases" for s in body["sources"])
    # The Q&A itself is saved, tagged with the matched topic.
    kinds = [(h["kind"], h["topic"]) for h in client.get("/history").json()]
    assert ("qa", "Machine Learning") in kinds


def test_tutor_without_history_is_not_grounded(client, llm_responses):
    llm_responses.append("General answer.")
    body = client.post("/tutor/ask", json={"question": "What is chlorophyll?"}).json()
    assert body["grounded"] is False and body["sources"] == []


def test_users_cannot_see_each_other(client, store):
    add_note(client, "SQL", "SQL join notes")
    assert store.list_items("someone-else") == []


def test_quiz_needs_history(client):
    assert client.post("/quiz", json={}).status_code == 400


def test_quiz_flow_records_result_and_hides_answers(client, llm_responses):
    add_note(client, "Databases", "SQL join query table")
    llm_responses.append(quiz_json(n=3, answer=1))

    quiz = client.post("/quiz", json={"num_questions": 3}).json()
    assert quiz["topic"] == "Databases"
    assert len(quiz["questions"]) == 3
    assert "answer_index" not in quiz["questions"][0]

    result = client.post(f"/quiz/{quiz['quiz_id']}/submit", json={"answers": [1, 0, 1]}).json()
    assert result["correct"] == 2 and result["total"] == 3
    assert result["score"] == round(2 / 3, 3)
    assert result["results"][1]["correct"] is False

    # Can't submit twice.
    again = client.post(f"/quiz/{quiz['quiz_id']}/submit", json={"answers": [1, 1, 1]})
    assert again.status_code == 409

    progress = client.get("/progress").json()
    assert progress["weakest_topic"] == "Databases"


def test_quiz_rejects_bad_answers(client, llm_responses):
    add_note(client, "Databases", "SQL join")
    llm_responses.append(quiz_json(n=2))
    quiz_id = client.post("/quiz", json={"num_questions": 2}).json()["quiz_id"]
    assert client.post(f"/quiz/{quiz_id}/submit", json={"answers": [1]}).status_code == 422
    assert client.post(f"/quiz/{quiz_id}/submit", json={"answers": [1, 7]}).status_code == 422


def test_malformed_quiz_from_model_returns_502(client, llm_responses):
    add_note(client, "Databases", "SQL join")
    llm_responses.append("Sorry, here are some questions: 1) what is a join")
    assert client.post("/quiz", json={}).status_code == 502


def test_rate_limit_becomes_friendly_429(store):
    from fastapi.testclient import TestClient

    from app.deps import get_embeddings, get_uid

    class QuotaEmbeddings:
        def embed_query(self, text):
            raise RuntimeError("429 RESOURCE_EXHAUSTED: quota exceeded")

    app.dependency_overrides[get_uid] = lambda: "user-1"
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_embeddings] = lambda: QuotaEmbeddings()
    try:
        r = TestClient(app, raise_server_exceptions=False).post(
            "/notes",
            json={"topic": "SQL", "text": "joins"},
            headers={"Origin": "http://localhost:5173"},
        )
        assert r.status_code == 429
        # The browser can only read the message if CORS headers are present.
        assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
        assert "Wait a minute" in r.json()["detail"]
    finally:
        app.dependency_overrides.clear()


def test_cors_allows_any_local_port(client):
    r = client.get("/health", headers={"Origin": "http://localhost:5174"})
    assert r.headers["access-control-allow-origin"] == "http://localhost:5174"
    r = client.get("/health", headers={"Origin": "https://evil.example.com"})
    assert "access-control-allow-origin" not in r.headers


def test_finished_quizzes_are_saved_and_reviewable(client, llm_responses):
    add_note(client, "Databases", "SQL join")
    llm_responses.append(quiz_json(n=3, answer=1))
    first = client.post("/quiz", json={"num_questions": 3}).json()["quiz_id"]
    llm_responses.append(quiz_json(n=2, answer=2))
    unfinished = client.post("/quiz", json={"num_questions": 2}).json()["quiz_id"]

    # Nothing in history until a quiz is submitted.
    assert client.get("/quizzes").json() == []
    client.post(f"/quiz/{first}/submit", json={"answers": [1, 0, 1]})

    history = client.get("/quizzes").json()
    assert [h["quiz_id"] for h in history] == [first]
    assert history[0]["correct"] == 2 and history[0]["total"] == 3

    review = client.get(f"/quizzes/{first}").json()
    assert review["topic"] == "Databases"
    assert [r["your_answer"] for r in review["result"]["results"]] == [1, 0, 1]
    assert review["result"]["missed_concepts"] == ["Concept 2"]
    assert len(review["questions"][0]["options"]) == 4

    # Unfinished quizzes can't be reviewed (that would reveal the answers).
    assert client.get(f"/quizzes/{unfinished}").status_code == 404


def test_tutor_chat_is_saved_in_order(client, llm_responses):
    add_note(client, "Machine Learning", "Gradient descent learning rate loss")
    llm_responses.extend(["First answer [1].", "Second answer."])
    client.post("/tutor/ask", json={"question": "What is the learning rate?"})
    client.post("/tutor/ask", json={"question": "And gradient descent?"})

    chat = client.get("/tutor/chat").json()
    assert [c["question"] for c in chat] == ["What is the learning rate?", "And gradient descent?"]
    assert chat[0]["answer"] == "First answer [1]."
    assert chat[0]["grounded"] is True and chat[0]["sources"][0]["topic"] == "Machine Learning"


def test_tutor_chat_is_private(client, store):
    client.post("/tutor/ask", json={"question": "Hi"})
    assert store.list_chats("someone-else") == []


def test_retake_gives_same_questions_shuffled_and_saves_new_result(client, llm_responses, store):
    add_note(client, "Databases", "Joins and indexes.")
    llm_responses.append(quiz_json(n=3, answer=1))
    first = client.post("/quiz", json={"num_questions": 3}).json()["quiz_id"]

    # Can't retake before finishing.
    assert client.post(f"/quizzes/{first}/retake").status_code == 404
    client.post(f"/quiz/{first}/submit", json={"answers": [1, 0, 1]})

    retake = client.post(f"/quizzes/{first}/retake").json()
    assert retake["quiz_id"] != first
    assert [q["question"] for q in retake["questions"]] == ["Question 1?", "Question 2?", "Question 3?"]
    assert "last time" in retake["reason"]

    # The correct option ("B") moved with the shuffle, and grading still works.
    right = [q["options"].index("B") for q in retake["questions"]]
    result = client.post(f"/quiz/{retake['quiz_id']}/submit", json={"answers": right}).json()
    assert result["correct"] == 3

    # Both attempts are in the history.
    assert len(client.get("/quizzes").json()) == 2
