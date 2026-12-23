from datetime import datetime, timedelta
from types import SimpleNamespace

from app.reminder_delivery import due_token, task_due_token


def reminder(**changes):
    values = dict(id=12, time="8:00 AM", frequency="Daily", details={})
    values.update(changes)
    return SimpleNamespace(**values)


def test_daily_window_and_midnight():
    now = datetime(2026, 12, 19, 8, 0)
    assert due_token(reminder(), now) == "12:2026-12-19"
    assert due_token(reminder(), now + timedelta(minutes=5)) == "12:2026-12-19"
    assert due_token(reminder(), now + timedelta(minutes=6)) is None
    assert due_token(reminder(time="23:59"), datetime(2026, 12, 20, 0, 1)) == "12:2026-12-19"


def test_weekly_custom_and_snooze():
    now = datetime(2026, 12, 19, 8, 0)  # Saturday
    assert due_token(reminder(frequency="Weekly"), now) is None
    assert due_token(reminder(frequency="Weekly", details={"weekday": 5}), now)
    assert due_token(reminder(frequency="Custom", details={"weekdays": [5, 6]}), now)
    assert due_token(reminder(frequency="Custom", details={"weekdays": [0]}), now) is None
    stamp = int((now + timedelta(minutes=15)).timestamp() * 1000)
    snoozed = reminder(details={"snoozedUntil": stamp})
    assert due_token(snoozed, now) is None
    assert due_token(snoozed, now + timedelta(minutes=15)) == f"12:snooze:{stamp}"


def test_legacy_custom_days():
    now = datetime(2026, 12, 19, 8, 0)
    legacy = reminder(frequency="Custom", details={"detail": "Sat & Sun · Custom"})
    assert due_token(legacy, now)
    assert due_token(legacy, now + timedelta(days=2)) is None
    assert due_token(reminder(frequency="Custom", details={"detail": "Custom"}), now) is None


def test_task_alarms_follow_date_repeat_and_enabled():
    task = SimpleNamespace(id=4, due_date="2026-12-19", due_time="09:00",
                           status="Pending", details={"remActive": True,
                           "rem": "30m before", "repeat": "Weekly"})
    assert task_due_token(task, datetime(2026, 12, 19, 8, 30)) == "task:4:2026-12-19"
    assert task_due_token(task, datetime(2026, 12, 20, 8, 30)) is None
    assert task_due_token(task, datetime(2026, 12, 26, 8, 30)) == "task:4:2026-12-26"
    task.details["rem"] = "8:15 AM"
    assert task_due_token(task, datetime(2026, 12, 19, 8, 15))
    task.details["remActive"] = False
    assert task_due_token(task, datetime(2026, 12, 19, 8, 15)) is None


def test_delivery_is_only_recorded_after_acknowledgement():
    from app import create_app
    from app.config import Config

    class TestConfig(Config):
        TESTING = True
        AUTH_DISABLED_FOR_TESTS = True
        SECRET_KEY = "test-only"
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"

    client = create_app(TestConfig).test_client()
    now = datetime.now().strftime("%H:%M")
    assert client.post("/api/alarms", json={
        "title": "Test", "time": now, "freq": "Daily"
    }).status_code == 201
    first = client.get("/api/reminders/due?delivery=ack").json["reminders"]
    assert len(first) == 1
    assert client.get("/api/reminders/due").json["reminders"] == []
    assert client.get("/api/reminders/due?delivery=ack").json["reminders"] == first
    assert client.post("/api/reminders/ack", json={"tokens": [first[0]["token"]]}).status_code == 200
    assert client.get("/api/reminders/due?delivery=ack").json["reminders"] == []
