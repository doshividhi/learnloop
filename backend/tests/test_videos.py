from app.deps import get_video_search
from app.main import app
from app.videos import VideoSearch, VideoSearchError, parse_results
from tests.conftest import quiz_json

PAYLOAD = {
    "items": [
        {
            "id": {"videoId": "abc123"},
            "snippet": {
                "title": "SQL Joins &#39;Explained&#39;",
                "channelTitle": "Data &amp; Code",
                "thumbnails": {"medium": {"url": "https://i.ytimg.com/vi/abc123/mqdefault.jpg"}},
            },
        },
        {"id": {"kind": "youtube#channel"}, "snippet": {}},  # not a video: skipped
    ]
}


def test_parse_results_decodes_titles_and_skips_non_videos():
    videos = parse_results(PAYLOAD)
    assert len(videos) == 1
    v = videos[0]
    assert v.title == "SQL Joins 'Explained'" and v.channel == "Data & Code"
    assert v.url == "https://www.youtube.com/watch?v=abc123"


def test_search_caches_for_a_day():
    calls = []
    clock = [1000.0]

    def fetch(query, n):
        calls.append(query)
        return PAYLOAD

    search = VideoSearch(fetch, now=lambda: clock[0])
    search.search("SQL LEFT JOIN")
    search.search("sql left join ")  # same concept, different case/spacing
    assert calls == ["SQL LEFT JOIN explained"]
    clock[0] += 25 * 60 * 60
    search.search("SQL LEFT JOIN")
    assert len(calls) == 2


def test_videos_endpoint_without_key_is_503(client):
    r = client.get("/videos", params={"concept": "SQL"})
    assert r.status_code == 503


def test_videos_endpoint_returns_cards(client):
    app.dependency_overrides[get_video_search] = lambda: VideoSearch(lambda q, n: PAYLOAD)
    body = client.get("/videos", params={"concept": "SQL LEFT JOIN"}).json()
    assert body[0]["video_id"] == "abc123"


def test_videos_endpoint_reports_quota(client):
    def fetch(q, n):
        raise VideoSearchError("Daily video search limit reached. Try again tomorrow.")

    app.dependency_overrides[get_video_search] = lambda: VideoSearch(fetch)
    r = client.get("/videos", params={"concept": "SQL"})
    assert r.status_code == 503 and "limit" in r.json()["detail"]


def test_quiz_submit_lists_missed_concepts(client, llm_responses):
    client.post("/notes", json={"topic": "Databases", "text": "SQL join"})
    llm_responses.append(quiz_json(n=3, answer=1))
    quiz_id = client.post("/quiz", json={"num_questions": 3}).json()["quiz_id"]
    result = client.post(f"/quiz/{quiz_id}/submit", json={"answers": [0, 1, 0]}).json()
    assert result["missed_concepts"] == ["Concept 1", "Concept 3"]
    assert result["results"][0]["concept"] == "Concept 1"
