"""The weekly study schedule: what each weekday asks for.

DSA days (Mon/Wed/Fri) get new problems + revisits, task-completion days
(Tue/Thu/Sat) get timed machine-coding practice, and a 30-min concept slot
rotates through the subjects. Sunday is for revising the week.

New DSA problems still come from the external sheet: `dsaNew` is a target to
hit, not something the planner picks. `dsaRevisit` is how many revisits the
planner schedules.

Pure functions over day keys; the only setting read is the ramp-up end date.
"""

from typing import Any, TypedDict

from app.config import get_settings
from app.logic.dates import parse

# First day this schedule applies; earlier days keep the old rules (no retroactive rest days).
SCHEDULE_START = "2026-12-02"

# Blocks you tick off by hand. DSA is tracked from logged attempts instead.
MANUAL_BLOCKS = ("task", "concept", "comm", "review")


class Block(TypedDict):
    key: str
    title: str
    detail: str
    minutes: int


class DayPlan(TypedDict):
    label: str
    dsaNew: int
    dsaRevisit: int
    conceptCategory: str
    blocks: list[Block]


_EXPLAIN = "Record yourself explaining one solution out loud (Point → Reason → Example → Point)."
_BOTH_SIDES = "Pick a tech decision, argue each side for 2 min, record it, fix one thing next time."

# weekday() -> (label, new, revisit, task minutes, topic category, concept minutes, comm drill)
# Fri and Sun categories alternate by week; see _category().
_WEEK: dict[int, tuple[str, int, int, int, str, int, str]] = {
    0: ("DSA day", 2, 2, 0, "database", 30, _EXPLAIN),
    1: ("Task day", 0, 2, 75, "backend", 30, "Explain your task approach out loud, as if to an interviewer."),
    2: ("DSA day", 2, 2, 0, "frontend", 30, _BOTH_SIDES),
    3: ("Task day", 0, 2, 75, "system_design", 30, _EXPLAIN),
    4: ("DSA day", 2, 2, 0, "", 30, _BOTH_SIDES),
    5: ("Task day", 0, 0, 120, "system_design", 60,
        "Write a 5-line pitch for a real work decision: context, options, recommendation, why, risk."),
    6: ("Revision day", 0, 5, 0, "", 45, "Listen back to this week's recordings."),
}


def _category(d, default: str) -> str:
    even = d.isocalendar().week % 2 == 0
    if d.weekday() == 4:
        return "backend" if even else "database"
    if d.weekday() == 6:
        return "devops" if even else "lld"
    return default


def _ramping(date: str) -> bool:
    until = get_settings().ramp_until
    return bool(until) and date <= until


def day_plan(date: str) -> DayPlan:
    d = parse(date)
    label, new, rev, task_min, category, concept_min, comm = _WEEK[d.weekday()]
    category = _category(d, category)

    # Ramp-up after a break: on DSA days, 1 new + 3 revisits instead of 2 + 2.
    if new and _ramping(date):
        new, rev = 1, 3

    blocks: list[Block] = []
    if new or rev:
        parts = ([f"{new} new from your sheet"] if new else []) + ([f"{rev} revisits"] if rev else [])
        blocks.append({"key": "dsa", "title": "DSA", "detail": " + ".join(parts), "minutes": 75 if new else 30})
    if task_min:
        blocks.append({
            "key": "task", "title": "Task completion",
            "detail": "Timed like a real machine-coding round." if task_min < 120 else "Bigger, interview-style task.",
            "minutes": task_min,
        })
    # Title is filled in by the API with the next pending topic of this category.
    blocks.append({"key": "concept", "title": "", "detail": "", "minutes": concept_min})
    blocks.append({"key": "comm", "title": "Communication", "detail": comm, "minutes": 10})
    if d.weekday() == 6:
        blocks.append({"key": "review", "title": "Weekly review", "detail": "Look back at the week and plan the next one.", "minutes": 15})

    return {"label": label, "dsaNew": new, "dsaRevisit": rev, "conceptCategory": category, "blocks": blocks}


def dsa_rest_day(date: str) -> bool:
    """Days the schedule asks for no DSA at all; they shouldn't break the DSA streak."""
    if date < SCHEDULE_START:
        return False
    p = day_plan(date)
    return p["dsaNew"] == 0 and p["dsaRevisit"] == 0


def with_progress(
    plan: DayPlan, ticked: set[str], dsa_new_done: int, dsa_done: bool, topic: dict[str, Any] | None, topic_done: bool
) -> dict[str, Any]:
    """Attach done flags to each block, and today's topic to the concept block, for the API."""
    blocks = []
    for b in plan["blocks"]:
        b = {**b, "done": dsa_done if b["key"] == "dsa" else b["key"] in ticked}
        if b["key"] == "concept":
            b["title"] = topic["title"] if topic else "List finished. Add a topic in Topics"
            b["topicId"] = str(topic["_id"]) if topic else None
            b["done"] = b["done"] or topic_done
        blocks.append(b)
    return {**plan, "blocks": blocks, "dsaNewDone": dsa_new_done}
