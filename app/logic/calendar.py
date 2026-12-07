"""One day's tasks with a status each, for the home screen calendar. Pure functions over prepared facts.

Status of a task on a day:
  done     - finished that day
  skipped  - not done, but a reason was logged (misses)
  missed   - a past day, not done, no reason
  pending  - today, not done yet
  upcoming - a future day
"""

from typing import Any, TypedDict

from app.logic import schedule

# Which miss objective a task's "couldn't do it" reason is stored under.
OBJECTIVE = {"dsa": "dsa", "concept": "topics", "workout": "workout"}

CATEGORY_LABEL = {
    "frontend": "Frontend", "backend": "Backend", "database": "Database", "system_design": "System design",
    "lld": "LLD", "devops": "DevOps", "other": "Other",
}


class Ref(TypedDict):
    id: str
    title: str


class DayFacts(TypedDict, total=False):
    ticked: set[str]  # schedule blocks ticked by hand
    dsaDone: bool  # every planned revisit attempted (stats.dsa_done_days)
    newDone: int  # new problems logged
    attempts: list[dict[str, Any]]  # {questionId, title, result, type}
    plannedRevisits: list[Ref]
    topicWork: dict[str, Ref]  # category -> topic completed / noted that day
    todayTopic: Ref | None  # today only: the concept slot's current topic
    todayTopicDone: bool
    workout: bool
    misses: dict[str, str]  # objective -> reason
    reviews: list[dict[str, Any]]  # {id, title, correct}: revisions done that day
    dueRevisions: list[Ref]  # revisions due that day, not yet done


def status(done: bool, date: str, today: str, reason: str | None) -> str:
    if done:
        return "done"
    if reason:
        return "skipped"
    if date < today:
        return "missed"
    return "pending" if date == today else "upcoming"


def _task(key: str, title: str, detail: str, done: bool, date: str, today: str, f: DayFacts, **extra: Any) -> dict[str, Any]:
    reason = (f.get("misses") or {}).get(OBJECTIVE.get(key, ""))
    st = status(done, date, today, reason)
    return {
        "key": key, "title": title, "detail": detail, "status": st,
        "reason": reason if st == "skipped" else None, "objective": OBJECTIVE.get(key), **extra,
    }


def _dsa(date: str, today: str, f: DayFacts, new_target: int, block_detail: str, minutes: int | None) -> dict[str, Any]:
    attempts = f.get("attempts") or []
    planned = f.get("plannedRevisits") or []
    tried = {a["questionId"] for a in attempts}
    new_done = f.get("newDone", 0)
    done = bool(f.get("dsaDone")) and new_done >= new_target

    items = [
        {"id": a["questionId"], "kind": "question", "title": a["title"], "done": True, "note": a["result"],
         "tag": a.get("type", "revisit")}
        for a in attempts
    ] + [
        {"id": q["id"], "kind": "question", "title": q["title"], "done": False, "note": None, "tag": "revisit"}
        for q in planned if q["id"] not in tried
    ]
    if date > today or (not attempts and not planned):
        detail = block_detail
    else:
        parts = [f"{min(new_done, new_target)}/{new_target} new"] if new_target else []
        if planned:
            parts.append(f"{sum(q['id'] in tried for q in planned)}/{len(planned)} revisits")
        if not parts:
            parts.append(f"{len(attempts)} solved")
        detail = " · ".join(parts)
    return _task("dsa", "DSA", detail, done, date, today, f, minutes=minutes, items=items)


def _concept(date: str, today: str, f: DayFacts, category: str, minutes: int | None) -> dict[str, Any]:
    worked = (f.get("topicWork") or {}).get(category)
    topic = worked
    if not topic and date == today:
        topic = f.get("todayTopic")
    done = "concept" in (f.get("ticked") or set()) or worked is not None or (date == today and bool(f.get("todayTopicDone")))
    label = CATEGORY_LABEL.get(category, "Concept")
    return _task(
        "concept", topic["title"] if topic else f"{label} concept", f"{label} · concept", done, date, today, f,
        minutes=minutes, topicId=topic["id"] if topic else None,
    )


def _revise(date: str, today: str, f: DayFacts) -> dict[str, Any] | None:
    reviews = f.get("reviews") or []
    due = f.get("dueRevisions") or []
    if not reviews and not due:
        return None
    items = [
        {"id": r["id"], "kind": "topic", "title": r["title"], "done": True, "note": "correct" if r["correct"] else "wrong"}
        for r in reviews
    ] + [{"id": t["id"], "kind": "topic", "title": t["title"], "done": False, "note": None} for t in due]
    detail = f"{len(reviews)}/{len(items)} explained without notes"
    return _task("revise", "Revise topics", detail, not due, date, today, f, items=items)


def day_tasks(date: str, today: str, f: DayFacts) -> dict[str, Any]:
    tasks: list[dict[str, Any]] = []
    ticked = f.get("ticked") or set()

    if date >= schedule.SCHEDULE_START:
        plan = schedule.day_plan(date)
        label = plan["label"]
        for b in plan["blocks"]:
            if b["key"] == "dsa":
                tasks.append(_dsa(date, today, f, plan["dsaNew"], b["detail"], b["minutes"]))
            elif b["key"] == "concept":
                tasks.append(_concept(date, today, f, plan["conceptCategory"], b["minutes"]))
            else:
                tasks.append(_task(b["key"], b["title"], b["detail"], b["key"] in ticked, date, today, f, minutes=b["minutes"]))
    else:
        # Before the weekly schedule: just the three daily objectives.
        label = "Daily goals"
        tasks.append(_dsa(date, today, f, 0, "Revisits from your plan", None))
        work = f.get("topicWork") or {}
        first = next(iter(work.values()), None)
        tasks.append(_task(
            "concept", first["title"] if first else "Topics", "Topic work", bool(work), date, today, f,
            minutes=None, topicId=first["id"] if first else None,
        ))

    revise = _revise(date, today, f)
    if revise:
        tasks.append(revise)
    tasks.append(_task("workout", "Workout", "Daily workout routine", bool(f.get("workout")), date, today, f, minutes=None))

    return {
        "date": date,
        "label": label,
        "tasks": tasks,
        "done": sum(t["status"] == "done" for t in tasks),
        "total": len(tasks),
    }
