"""The weekly study schedule: what each weekday asks for.

DSA days (Mon/Wed/Fri) get new problems + revisits, task-completion days
(Tue/Thu/Sat) get timed machine-coding practice, and every day has a concept
slot for any topic you pick from your list. Sunday is for revising the week.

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
    blocks: list[Block]


_EXPLAIN = "Record yourself explaining one solution out loud (Point → Reason → Example → Point)."
_BOTH_SIDES = "Pick a tech decision, argue each side for 2 min, record it, fix one thing next time."

# weekday() -> (label, new, revisit, task minutes, concept minutes, comm drill)
_WEEK: dict[int, tuple[str, int, int, int, int, str]] = {
    0: ("DSA day", 2, 2, 0, 30, _EXPLAIN),
    1: ("Task day", 0, 2, 75, 30, "Explain your task approach out loud, as if to an interviewer."),
    2: ("DSA day", 2, 2, 0, 30, _BOTH_SIDES),
    3: ("Task day", 0, 2, 75, 30, _EXPLAIN),
    4: ("DSA day", 2, 2, 0, 30, _BOTH_SIDES),
    5: ("Task day", 0, 0, 120, 60,
        "Write a 5-line pitch for a real work decision: context, options, recommendation, why, risk."),
    6: ("Revision day", 0, 5, 0, 45, "Listen back to this week's recordings."),
}

CONCEPT_TITLE = "Learn a topic"
CONCEPT_DETAIL = "Any topic from your list. Done when you complete it or add a note."


def _ramping(date: str) -> bool:
    until = get_settings().ramp_until
    return bool(until) and date <= until


def day_plan(date: str) -> DayPlan:
    d = parse(date)
    label, new, rev, task_min, concept_min, comm = _WEEK[d.weekday()]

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
    blocks.append({"key": "concept", "title": CONCEPT_TITLE, "detail": CONCEPT_DETAIL, "minutes": concept_min})
    blocks.append({"key": "comm", "title": "Communication", "detail": comm, "minutes": 10})
    if d.weekday() == 6:
        blocks.append({"key": "review", "title": "Weekly review", "detail": "Look back at the week and plan the next one.", "minutes": 15})

    return {"label": label, "dsaNew": new, "dsaRevisit": rev, "blocks": blocks}


def dsa_rest_day(date: str) -> bool:
    """Days the schedule asks for no DSA at all; they shouldn't break the DSA streak."""
    if date < SCHEDULE_START:
        return False
    p = day_plan(date)
    return p["dsaNew"] == 0 and p["dsaRevisit"] == 0


def with_progress(
    plan: DayPlan, ticked: set[str], dsa_new_done: int, dsa_done: bool, topics: list[dict[str, Any]]
) -> dict[str, Any]:
    """Attach done flags to each block for the API. `topics`: ones completed or noted that day, in any category."""
    blocks = []
    for b in plan["blocks"]:
        b = {**b, "done": dsa_done if b["key"] == "dsa" else b["key"] in ticked}
        if b["key"] == "concept":
            b["done"] = b["done"] or bool(topics)
            if topics:
                b["title"] = ", ".join(t["title"] for t in topics)
            b["topicId"] = str(topics[0]["_id"]) if topics else None
        blocks.append(b)
    return {**plan, "blocks": blocks, "dsaNewDone": dsa_new_done}
