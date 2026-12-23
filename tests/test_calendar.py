from datetime import date, timedelta

from app import create_app
from app.config import Config
from app.extensions import db


class TestConfig(Config):
    TESTING = True
    AUTH_DISABLED_FOR_TESTS = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


def test_shared_schedule_and_weekly_completions():
    app = create_app(TestConfig)
    client = app.test_client()
    today = date.today()
    client.put("/api/state/tasks", json=[{"id": 1, "title": "Study task",
        "date": today.isoformat(), "status": "Pending"}])
    day = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[today.weekday()]
    created = client.post("/api/calendar/activity", json={
        "title": "Weekly activity", "day": day, "time": "09:00", "tag": "Study"})
    assert created.status_code == 201
    activity_id = created.json["id"]
    week = client.get("/api/calendar/week").json["days"][today.isoformat()]
    assert {i["kind"] for i in week} == {"task", "activity"}
    assert client.patch(f"/api/calendar/activity/{activity_id}", json={
        "done": True, "date": today.isoformat()}).status_code == 200
    assert next(i for i in client.get("/api/today").json["items"] if i["kind"] == "activity")["done"]
    next_week = today + timedelta(days=7)
    future = client.get("/api/calendar/week?date=" + next_week.isoformat()).json["days"][next_week.isoformat()]
    assert not next(i for i in future if i["kind"] == "activity")["done"]
    assert client.delete(f"/api/calendar/activity/{activity_id}").status_code == 200
    assert all(i["kind"] == "task" for i in client.get("/api/today").json["items"])
    assert client.delete("/api/calendar/task/1").status_code == 200
    assert client.get("/api/today").json["items"] == []
    with app.app_context():
        db.drop_all()
