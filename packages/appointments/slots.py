import random
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from appointments.models import Slot

TZ = ZoneInfo("Europe/Berlin")
_GRID = [time(8 + i // 2, 30 * (i % 2)) for i in range(20)]  # 08:00 .. 17:30


def generate_slots(practice_id: str, day: date) -> list[Slot]:
    if day.weekday() >= 5:
        return []
    rng = random.Random(f"{practice_id}:{day.isoformat()}")
    times = sorted(rng.sample(_GRID, rng.randint(4, 10)))
    return [Slot.make(practice_id, datetime.combine(day, t, tzinfo=TZ)) for t in times]


def slots_between(practice_id: str, start: datetime, end: datetime) -> list[Slot]:
    result: list[Slot] = []
    day = start.astimezone(TZ).date()
    last = end.astimezone(TZ).date()
    while day <= last:
        result.extend(s for s in generate_slots(practice_id, day) if start <= s.start < end)
        day += timedelta(days=1)
    return result
