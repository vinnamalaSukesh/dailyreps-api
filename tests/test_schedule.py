from app.logic import schedule

# 2026-12-07 is a Monday.
MON, TUE, SAT, SUN = "2026-12-14", "2026-12-15", "2026-12-19", "2026-12-20"


def keys(date):
    return [b["key"] for b in schedule.day_plan(date)["blocks"]]


def test_weekly_shape():
    mon = schedule.day_plan(MON)
    assert (mon["dsaNew"], mon["dsaRevisit"]) == (2, 2)
    assert keys(MON) == ["dsa", "concept", "comm"]
    assert keys(TUE) == ["dsa", "task", "concept", "comm"]
    assert schedule.day_plan(TUE)["dsaRevisit"] == 2
    assert keys(SAT) == ["task", "concept", "comm"]
    assert schedule.day_plan(SUN)["dsaRevisit"] == 5 and "review" in keys(SUN)


def test_ramp_up(monkeypatch):
    monkeypatch.setattr(schedule, "_ramping", lambda d: d <= "2026-12-08")
    p = schedule.day_plan("2026-12-07")  # Monday, ramping
    assert (p["dsaNew"], p["dsaRevisit"]) == (1, 3)
    assert schedule.day_plan("2026-12-08")["dsaRevisit"] == 2  # Tuesday: no new, unchanged


def test_concept_block_has_no_suggestion():
    concept = next(b for b in schedule.day_plan(MON)["blocks"] if b["key"] == "concept")
    assert concept["title"] == schedule.CONCEPT_TITLE and "conceptCategory" not in schedule.day_plan(MON)


def test_concept_done_by_any_topic():
    topics = [{"_id": "a", "title": "React hooks"}, {"_id": "b", "title": "CAP theorem"}]
    out = schedule.with_progress(schedule.day_plan(MON), set(), 0, False, topics)
    concept = next(b for b in out["blocks"] if b["key"] == "concept")
    assert concept["done"] and concept["title"] == "React hooks, CAP theorem" and concept["topicId"] == "a"
    empty = schedule.with_progress(schedule.day_plan(MON), set(), 0, False, [])
    assert not next(b for b in empty["blocks"] if b["key"] == "concept")["done"]
