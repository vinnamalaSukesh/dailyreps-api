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


def test_alternating_categories():
    assert {schedule.day_plan(d)["conceptCategory"] for d in (SUN, "2026-12-27")} == {"devops", "lld"}
    assert {schedule.day_plan(d)["conceptCategory"] for d in ("2026-12-18", "2026-12-25")} == {"backend", "database"}
    assert schedule.day_plan(MON)["conceptCategory"] == "database"


def test_concept_block_shows_topic_title():
    t = {"_id": "abc", "title": "SQL joins"}
    out = schedule.with_progress(schedule.day_plan(MON), set(), 0, False, t, True)
    concept = next(b for b in out["blocks"] if b["key"] == "concept")
    assert concept["title"] == "SQL joins" and concept["topicId"] == "abc" and concept["done"]


def test_rest_day_only_after_start():
    assert schedule.dsa_rest_day(SAT)
    assert not schedule.dsa_rest_day("2026-11-28")  # Saturday before the schedule began
    assert not schedule.dsa_rest_day(MON)
