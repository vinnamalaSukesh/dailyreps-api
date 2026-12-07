"""Tasks and their status for a range of days: the home screen calendar."""

from collections import defaultdict
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, HTTPException, Query

from app.db import get_db
from app.logic import calendar, schedule
from app.logic.dates import add_days, diff_days, today_key
from app.routers.topics import todays_topic
from app.services import planner, stats

router = APIRouter(tags=["days"])

DATE = r"^\d{4}-\d{2}-\d{2}$"
MAX_RANGE_DAYS = 62


def _ref(doc: dict[str, Any]) -> calendar.Ref:
    return {"id": str(doc["_id"]), "title": doc["title"]}


@router.get("/days")
async def days(start: str = Query(pattern=DATE), end: str = Query(pattern=DATE)):
    """Every day from start to end (inclusive) with its tasks, each marked done/skipped/missed/pending/upcoming."""
    span = diff_days(start, end)
    if not 0 <= span <= MAX_RANGE_DAYS:
        raise HTTPException(422, f"Range must be 1 to {MAX_RANGE_DAYS + 1} days")
    db = get_db()
    today = today_key()
    in_range = {"$gte": start, "$lte": end}
    if start <= today <= end:
        await planner.ensure_plan(today)

    attempts = await db.attempts.find({"date": in_range}, {"questionId": 1, "date": 1, "result": 1, "type": 1}).to_list(None)
    plans = {p["date"]: p for p in await db.plans.find({"date": in_range}, {"date": 1, "revisitQs": 1}).to_list(None)}
    qids = {a["questionId"] for a in attempts} | {q for p in plans.values() for q in p.get("revisitQs", [])}
    titles = {
        str(q["_id"]): q["title"]
        for q in await db.questions.find({"_id": {"$in": [ObjectId(i) for i in qids if ObjectId.is_valid(i)]}}, {"title": 1}).to_list(None)
    }

    ticked: dict[str, set[str]] = defaultdict(set)
    for log in await db.schedule_logs.find({"date": in_range}, {"date": 1, "block": 1}).to_list(None):
        ticked[log["date"]].add(log["block"])
    workouts = {w["date"] for w in await db.workout_logs.find({"date": in_range, "completed": True}, {"date": 1}).to_list(None)}
    misses: dict[str, dict[str, str]] = defaultdict(dict)
    for m in await db.misses.find({"date": in_range}).to_list(None):
        misses[m["date"]][m["objective"]] = m["reason"]
    dsa_days = await stats.dsa_done_days(start)

    # Topic work by day: completed or noted -> concept slot; revised -> revise task.
    topic_work: dict[str, dict[str, calendar.Ref]] = defaultdict(dict)
    reviews: dict[str, list[dict[str, Any]]] = defaultdict(list)
    revising: list[dict[str, Any]] = []
    for t in await db.topics.find({}, {"title": 1, "category": 1, "completedAt": 1, "comments": 1, "reviews": 1, "revision": 1}).to_list(None):
        for d in {t.get("completedAt")} | {c["date"] for c in t.get("comments", [])}:
            if d and start <= d <= end:
                topic_work[d].setdefault(t.get("category", "other"), _ref(t))
        for r in t.get("reviews", []):
            if start <= r["date"] <= end:
                reviews[r["date"]].append({**_ref(t), "correct": r["correct"]})
        if t.get("revision"):
            revising.append(t)

    out = []
    for i in range(span + 1):
        date = add_days(start, i)
        day_attempts = [a for a in attempts if a["date"] == date]
        facts: calendar.DayFacts = {
            "ticked": ticked[date],
            "dsaDone": date in dsa_days,
            "newDone": sum(a.get("type") == "new" for a in day_attempts),
            "attempts": [
                {"questionId": a["questionId"], "title": titles.get(a["questionId"], "Deleted question"),
                 "result": a["result"], "type": a.get("type", "revisit")}
                for a in day_attempts
            ],
            "plannedRevisits": [{"id": q, "title": titles[q]} for q in plans.get(date, {}).get("revisitQs", []) if q in titles],
            "topicWork": topic_work[date],
            "workout": date in workouts,
            "misses": misses[date],
            "reviews": reviews[date],
        }
        if date == today:
            facts["dueRevisions"] = [
                _ref(t) for t in revising if t["revision"]["nextAt"] <= today and t["revision"].get("lastAt") != today
            ]
            if date >= schedule.SCHEDULE_START:
                topic, worked = await todays_topic(schedule.day_plan(date)["conceptCategory"], date)
                facts["todayTopic"] = _ref(topic) if topic else None
                facts["todayTopicDone"] = worked
        elif date > today:
            facts["dueRevisions"] = [_ref(t) for t in revising if t["revision"]["nextAt"] == date]
        out.append(calendar.day_tasks(date, today, facts))

    return {"today": today, "days": out}
