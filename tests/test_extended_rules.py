from datetime import date, timedelta
from types import SimpleNamespace

from app.expert import due_date
from app.rules_extended import EXTENDED_RULES, extended_conditions


def task(id, title, day, time="8:00 AM", duration="15 min", **kwargs):
    return SimpleNamespace(id=id, title=title, due_date=day, due_time=time, duration=duration,
        status=kwargs.get("status", "Pending"), priority=kwargs.get("priority", "Medium"),
        category=kwargs.get("category", "Study"), scheduling=kwargs.get("scheduling", "Flexible"),
        details=kwargs.get("details", {}))


def test_all_extended_rules_have_a_trigger_example():
    today = date(2030, 1, 7)
    day = lambda offset: (today + timedelta(days=offset)).isoformat()
    tasks = [
        task(1, "Late", day(-1), priority="High"),
        task(2, "Long", day(0), "8:00 AM", "180 min", scheduling="Fixed"),
        task(3, "Session", day(0), "10:00 AM", "120 min", scheduling="Fixed"),
        task(4, "Duplicate", day(0), "12:05 PM"),
        task(5, "Duplicate", day(0), "6:00 AM"),
        task(6, "Short", day(0), "1:00 PM"),
        task(7, "Tomorrow A", day(1), priority="High"),
        task(8, "Tomorrow B", day(1), priority="High"),
        task(9, "Low", day(2), priority="Low"),
        task(10, "Incomplete", None, time=None, duration=None, scheduling="Fixed"),
    ]
    activities = [SimpleNamespace(day="Mon", title="Lecture", time="9:00 AM", category="University")]
    fields = ["", "", "", "07:00", "01:00", "", "Breakfast 8:30 AM"]
    results = extended_conditions(tasks, activities, fields, [], today, due_date)
    assert set(results) == set(EXTENDED_RULES)
    assert [key for key, (triggered, _) in results.items() if not triggered] == []


def test_empty_data_does_not_trigger_advisory_rules():
    results = extended_conditions([], [], [], [], date.today(), due_date)
    assert not any(triggered for triggered, _ in results.values())
