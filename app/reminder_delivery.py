"""Determine which local-time reminders are ready for delivery."""
from datetime import datetime, timedelta
import re

from .scheduling import minutes

GRACE = timedelta(minutes=5)
DAY_NAMES = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def reminder_days(details, frequency):
    """Read selected days, including older reminders stored as display text."""
    if frequency == "Weekly" and type(details.get("weekday")) is int:
        return [details["weekday"]]
    if frequency == "Custom" and isinstance(details.get("weekdays"), list):
        return [d for d in details["weekdays"] if type(d) is int and 0 <= d <= 6]
    words = re.findall(r"[a-z]+", str(details.get("detail", "")).lower())
    found = [i for i, name in enumerate(DAY_NAMES) if any(w.startswith(name) for w in words)]
    return found[:1] or [6] if frequency == "Weekly" else found


def due_token(reminder, now):
    """Return a stable occurrence ID within the delivery window, if any."""
    details = reminder.details or {}
    snoozed = details.get("snoozedUntil")
    if isinstance(snoozed, (int, float)) and not isinstance(snoozed, bool):
        elapsed = now.timestamp() - snoozed / 1000
        if 0 <= elapsed <= GRACE.total_seconds():
            return f"{reminder.id}:snooze:{snoozed}"
        if elapsed < 0:
            return None
    at = minutes(reminder.time)
    if at is None:
        return None
    for day in (now.date(), (now - timedelta(days=1)).date()):
        scheduled = datetime.combine(day, datetime.min.time()) + timedelta(minutes=at)
        if not timedelta(0) <= now - scheduled <= GRACE:
            continue
        if reminder.frequency in ("Weekly", "Custom") and day.weekday() not in reminder_days(details, reminder.frequency):
            continue
        if reminder.frequency not in ("Daily", "Weekly", "Custom"):
            continue
        return f"{reminder.id}:{day.isoformat()}"
    return None


def task_alarm_time(task):
    """Return the alarm minute and optional offset from the task start."""
    value = str((task.details or {}).get("rem") or "").strip()
    match = re.fullmatch(r"(\d+)\s*(m|min|minutes?|h|hours?)\s+before", value, re.I)
    if match:
        offset = int(match[1]) * (60 if match[2].lower().startswith("h") else 1)
        start = minutes(task.due_time)
        return (start, offset) if start is not None else (None, 0)
    return minutes(value), 0


def task_due_token(task, now):
    from .expert import due_date
    details = task.details or {}
    if not details.get("remActive") or task.status == "Completed":
        return None
    snoozed = details.get("alarmSnoozedUntil")
    if isinstance(snoozed, (int, float)):
        elapsed = now.timestamp() - snoozed / 1000
        if 0 <= elapsed <= GRACE.total_seconds():
            return f"task:{task.id}:snooze:{snoozed}"
        if elapsed < 0:
            return None
    first = due_date(task)
    at, offset = task_alarm_time(task)
    if first is None or at is None:
        return None
    frequency = details.get("repeat", "Once")
    # Include future task dates for alarms that fall before midnight.
    for delta in range(-1, 8):
        day = now.date() + timedelta(days=delta)
        elapsed_days = (day - first).days
        if elapsed_days < 0 or (frequency == "Once" and elapsed_days != 0):
            continue
        if frequency == "Weekly" and elapsed_days % 7:
            continue
        if frequency not in ("Once", "Daily", "Weekly"):
            continue
        alarm = datetime.combine(day, datetime.min.time()) + timedelta(minutes=at - offset)
        if timedelta(0) <= now - alarm <= GRACE:
            return f"task:{task.id}:{day.isoformat()}"
    return None
