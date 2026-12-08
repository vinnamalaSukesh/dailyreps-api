from app.logic import calendar

# 2026-12-14 is a Monday (DSA day): dsa, concept (database), comm.
MON, SAT = "2026-12-14", "2026-12-19"


def by_key(day):
    return {t["key"]: t for t in day["tasks"]}


def test_status_order():
    assert calendar.status(True, "2026-12-01", MON, "tired") == "done"
    assert calendar.status(False, "2026-12-01", MON, "tired") == "skipped"
    assert calendar.status(False, "2026-12-01", MON, None) == "missed"
    assert calendar.status(False, MON, MON, None) == "pending"
    assert calendar.status(False, "2026-12-20", MON, None) == "upcoming"


def test_past_day_mixed():
    facts = {
        "ticked": {"comm"},
        "dsaDone": True,
        "newDone": 2,
        "attempts": [
            {"questionId": "q1", "title": "Two Sum", "result": "solved", "type": "new"},
            {"questionId": "q2", "title": "3Sum", "result": "failed", "type": "new"},
        ],
        "plannedRevisits": [],
        "misses": {"workout": "sore"},
        "learned": [],
    }
    t = by_key(calendar.day_tasks(MON, "2026-12-16", facts))
    assert t["dsa"]["status"] == "done" and t["dsa"]["detail"] == "2/2 new"
    assert [i["title"] for i in t["dsa"]["items"]] == ["Two Sum", "3Sum"]
    assert t["comm"]["status"] == "done"
    assert t["concept"]["status"] == "missed" and t["concept"]["title"] == "Learn a topic"
    assert t["workout"]["status"] == "skipped" and t["workout"]["reason"] == "sore"


def test_dsa_needs_new_target():
    facts = {"dsaDone": True, "newDone": 1, "attempts": [{"questionId": "q1", "title": "A", "result": "solved", "type": "new"}]}
    assert by_key(calendar.day_tasks(MON, MON, facts))["dsa"]["status"] == "pending"


def test_unattempted_revisits_listed():
    facts = {"plannedRevisits": [{"id": "q9", "title": "Jump Game"}]}
    dsa = by_key(calendar.day_tasks(MON, MON, facts))["dsa"]
    assert dsa["items"] == [{"id": "q9", "kind": "question", "title": "Jump Game", "done": False, "note": None, "tag": "revisit"}]
    assert dsa["detail"] == "0/2 new · 0/1 revisits"


def test_concept_counts_any_topic():
    pending = by_key(calendar.day_tasks(MON, MON, {}))["concept"]
    assert pending["status"] == "pending" and pending["title"] == "Learn a topic" and pending["topicId"] is None

    one = by_key(calendar.day_tasks(MON, MON, {"learned": [{"id": "t1", "title": "React hooks"}]}))["concept"]
    assert one["status"] == "done" and one["title"] == "React hooks" and one["topicId"] == "t1"

    two = [{"id": "t1", "title": "React hooks"}, {"id": "t2", "title": "CAP theorem"}]
    many = by_key(calendar.day_tasks(MON, SAT, {"learned": two}))["concept"]
    assert many["status"] == "done" and many["title"] == "React hooks, CAP theorem" and len(many["items"]) == 2


def test_future_day_and_revise():
    day = calendar.day_tasks(SAT, MON, {"dueRevisions": [{"id": "t2", "title": "CAP"}]})
    t = by_key(day)
    assert "dsa" not in t and t["task"]["status"] == "upcoming"
    assert t["revise"]["status"] == "upcoming" and t["revise"]["items"][0]["title"] == "CAP"
    assert day["done"] == 0 and day["total"] == len(day["tasks"])


def test_before_schedule_start():
    day = calendar.day_tasks("2026-11-25", MON, {"workout": True})
    assert [t["key"] for t in day["tasks"]] == ["dsa", "concept", "workout"]
    assert by_key(day)["workout"]["status"] == "done"
