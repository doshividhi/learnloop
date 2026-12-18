from app.models import HistoryItem
from app.quiz import pick_topic, topic_stats
from app.rag import format_context, retrieve


def item(i, topic, kind="note", emb=None, score=None):
    return HistoryItem(id=str(i), kind=kind, topic=topic, text=f"text {i}", embedding=emb, score=score)


def test_retrieve_ranks_by_similarity_and_filters():
    items = [item(1, "a", emb=[1, 0]), item(2, "b", emb=[0.7, 0.7]), item(3, "c", emb=[0, 1]), item(4, "d")]
    hits = retrieve([1, 0], items, top_k=3, min_score=0.5)
    assert [h.item.id for h in hits] == ["1", "2"]


def test_retrieve_handles_empty():
    assert retrieve([1, 0], [], top_k=3, min_score=0) == []
    assert format_context([]) == "(no relevant history yet)"


def test_pick_topic_prefers_lowest_score():
    items = [
        item(1, "SQL", kind="quiz_result", score=0.9),
        item(2, "ML", kind="quiz_result", score=0.4),
        item(3, "ML", kind="quiz_result", score=0.6),
    ]
    topic, reason = pick_topic(items)
    assert topic == "ML" and "50%" in reason


def test_pick_topic_falls_back_to_unquizzed():
    items = [item(1, "SQL", kind="quiz_result", score=0.95), item(2, "Biology"), item(3, "Biology", kind="qa")]
    assert pick_topic(items)[0] == "Biology"


def test_pick_topic_empty():
    assert pick_topic([])[0] is None


def test_topic_stats_merges_case():
    stats = topic_stats([item(1, "SQL"), item(2, "sql", kind="qa")])
    assert len(stats) == 1 and stats[0].notes == 1 and stats[0].questions_asked == 1
