from datetime import date, timedelta

from app import create_app
from app.config import Config
from app.extensions import db
from app.models import TaskCompletionHistory
from app.storage import DAYS


class TestConfig(Config):
    TESTING = True
    AUTH_DISABLED_FOR_TESTS = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


def test_today_counts_and_persisted_completion():
    app = create_app(TestConfig)
    client = app.test_client()
    day = date.today()
    client.put("/api/state/tasks", json=[
        {"id": 1, "title": "Today task", "date": day.isoformat(), "status": "Awaiting Materials"},
        {"id": 2, "title": "Tomorrow task", "date": (day + timedelta(days=1)).isoformat(),
         "dateKey": "today", "status": "Pending"}])
    client.put("/api/state/schedules", json={DAYS[day.weekday()]: [
        {"title": "Lecture", "time": "09:00", "tag": "University", "done": False}]})
    items = client.get("/api/today").json["items"]
    assert len(items) == 2
    page = client.get("/dashboard")
    assert page.status_code == 200
    assert b"Today task" in page.data and b"Lecture" in page.data
    activity = next(i for i in items if i["kind"] == "activity")
    assert client.patch("/api/today/task/1", json={"done": True}).status_code == 200
    assert client.patch(f'/api/today/activity/{activity["id"]}', json={"done": True}).status_code == 200
    assert all(i["done"] for i in client.get("/api/today").json["items"])
    assert client.patch("/api/today/task/1", json={"done": False}).status_code == 200
    assert client.get("/api/state").json["tasks"][0]["status"] == "Awaiting Materials"
    assert client.patch("/api/today/task/2", json={"done": True}).status_code == 404
    assert client.patch("/api/today/task/1", json={"done": "yes"}).status_code == 400
    with app.app_context():
        assert TaskCompletionHistory.query.count() >= 2
        db.drop_all()
