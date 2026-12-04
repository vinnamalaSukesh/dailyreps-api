"""Tick off today's hand-tracked schedule blocks (task completion, concept, communication, review)."""

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException

from app.db import get_db
from app.logic import schedule
from app.logic.dates import today_key

router = APIRouter(prefix="/schedule", tags=["schedule"])


def _check(block: str, date: str) -> None:
    keys = {b["key"] for b in schedule.day_plan(date)["blocks"]}
    if block not in schedule.MANUAL_BLOCKS or block not in keys:
        raise HTTPException(404, f"No '{block}' block to tick today")


@router.put("/{block}")
async def mark_done(block: str):
    date = today_key()
    _check(block, date)
    await get_db().schedule_logs.update_one(
        {"date": date, "block": block}, {"$set": {"doneAt": datetime.now(UTC)}}, upsert=True
    )
    return {"date": date, "block": block, "done": True}


@router.delete("/{block}", status_code=204)
async def unmark(block: str):
    date = today_key()
    _check(block, date)
    await get_db().schedule_logs.delete_one({"date": date, "block": block})
