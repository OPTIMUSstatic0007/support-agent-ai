"""Free appointment times, worked out from staff hours, closed days and existing requests."""

import re
import zlib
from datetime import date, datetime, time, timedelta

from app.db.store import Store
from app.packs import DAYS, Pack

STEP = timedelta(minutes=30)
DAYS_AHEAD = 14
WEEKDAYS = [
    r"mon(day)?|somwar|somvar|सोमवार", r"tue(s|sday)?|mangalwar|mangalvar|मंगलवार", r"wed(nesday)?|budhwar|budhvar|बुधवार",
    r"thu(rs|rsday)?|guruwar|guruvar|गुरुवार", r"fri(day)?|shukrawar|shukravar|शुक्रवार",
    r"sat(urday)?|shaniwar|shanivar|शनिवार", r"sun(day)?|raviwar|ravivar|itwar|रविवार|इतवार",
]
PARTS = {
    "morning": (r"morning|subah|सुबह", time(0), time(12)),
    "afternoon": (r"afternoon|dopahar|दोपहर", time(12), time(16)),
    "evening": (r"evening|shaam|sham|शाम", time(16), time(23, 59)),
}


def _has(pattern: str, text: str) -> bool:
    return re.search(rf"(?<!\w)({pattern})(?!\w)", text, re.I) is not None


def asked_day(text: str, today: date) -> date | None:
    if _has(r"day after tomorrow|parso|परसों", text):
        return today + timedelta(days=2)
    if _has(r"tomorrow|kal|कल", text):
        return today + timedelta(days=1)
    if _has(r"today|aaj|आज", text):
        return today
    for number, pattern in enumerate(WEEKDAYS):
        if _has(pattern, text):
            return today + timedelta(days=(number - today.weekday()) % 7)
    return None


def asked_part(text: str) -> str | None:
    return next((name for name, (pattern, *_) in PARTS.items() if _has(pattern, text)), None)


def slot_label(when: datetime, person: dict | None = None) -> str:
    clock = when.strftime("%I:%M %p").lstrip("0").lower()
    label = f"{when:%a} {when.day} {when:%b}, {clock}"
    return f"{label}, {person['name']}" if person else label


def day_label(day: date) -> str:
    return f"{day:%A} {day.day} {day:%b}"


def _clock(text: str) -> time:
    return time.fromisoformat(text)


def free_slots(
    pack: Pack, store: Store, staff: list[dict] | None = None, day: date | None = None, part: str | None = None
) -> list[tuple[datetime, dict]]:
    now = store.now()
    taken = {
        (t.data.get("when"), t.data.get("staff_id"))
        for t in store.tickets(pack.id, "appointment")
        if t.status != "declined"
    }
    days = [day] if day else [now.date() + timedelta(days=n) for n in range(DAYS_AHEAD)]
    slots = []
    for current in days:
        if not now.date() <= current < now.date() + timedelta(days=60):
            continue
        opening = pack.hours.get(DAYS[current.weekday()]) if pack.hours else None
        if not opening:
            continue
        for person in staff or pack.records("staff"):
            if DAYS[current.weekday()] not in person["days"]:
                continue
            when = datetime.combine(current, max(_clock(person["from"]), _clock(opening[0])))
            end = datetime.combine(current, min(_clock(person["to"]), _clock(opening[1])))
            while when + STEP <= end:
                # A fixed third of the times is shown as already booked, so the demo looks like a real diary.
                busy = zlib.crc32(f"{person['id']}{when.isoformat()}".encode()) % 3 == 0
                inside = part is None or PARTS[part][1] <= when.time() < PARTS[part][2]
                if when > now and inside and not busy and (when.isoformat(), person["id"]) not in taken:
                    slots.append((when, person))
                when += STEP
    return sorted(slots, key=lambda s: (s[0], s[1]["id"]))


def spread(slots: list[tuple[datetime, dict]], count: int = 6) -> list[tuple[datetime, dict]]:
    """A few choices across the list instead of the first few in a row."""
    if len(slots) <= count:
        return slots
    step = len(slots) / count
    return [slots[int(i * step)] for i in range(count)]
