from datetime import datetime, timedelta

from app import create_app
from app.config import Config
from app.extensions import db
from app.models import Task
from app.reminder_delivery import task_due_token
from app.storage import local_user


class TestConfig(Config):
    TESTING = True
    AUTH_DISABLED_FOR_TESTS = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


def test_reminder_controls():
    app = create_app(TestConfig)
    client = app.test_client()
    data = {"title": "Study", "time": "09:00", "freq": "Custom", "weekdays": [0, 2]}
    assert client.post("/api/alarms", json={**data, "weekdays": []}).status_code == 400
    result = client.post("/api/alarms", json=data)
    assert result.status_code == 201
    url = "/api/alarms/reminder/" + str(result.json["id"])
    assert client.patch(url, json={"action": "toggle", "enabled": False}).json["enabled"] is False
    assert client.patch(url, json={"action": "snooze"}).json["snoozedUntil"]
    assert "snoozedUntil" not in client.patch(url, json={"action": "unsnooze"}).json
    assert client.patch(url, json={**data, "action": "edit", "title": "Reading"}).json["title"] == "Reading"
    assert len(client.get("/api/alarms").json["alarms"]) == 1
    assert client.delete(url).status_code == 200
    assert client.get("/api/alarms").json["alarms"] == []


def test_task_alarm_controls():
    app = create_app(TestConfig)
    client = app.test_client()
    client.put("/api/state/tasks", json=[{"id": 1, "title": "Lab", "date": "2026-12-19",
        "time": "09:00", "status": "Pending", "repeat": "Once", "rem": "30m before", "remActive": False}])
    url = "/api/alarms/task/1"
    assert client.patch(url, json={"action": "toggle", "enabled": True}).json["enabled"]
    assert client.patch(url, json={"action": "edit", "time": "08:15"}).json["time"] == "08:15"
    result = client.patch(url, json={"action": "snooze"})
    assert result.json["snoozedUntil"]
    with app.app_context():
        task = db.session.get(Task, 1)
        when = datetime.fromtimestamp(result.json["snoozedUntil"] / 1000)
        assert ":snooze:" in task_due_token(task, when)
    assert client.patch(url, json={"action": "unsnooze"}).json["snoozedUntil"] is None
    assert client.delete(url).status_code == 405


def test_task_and_reminder_share_alarm():
    app = create_app(TestConfig)
    client = app.test_client()
    created = client.post("/api/tasks", json={
        "title": "Lab", "date": "2026-12-19", "time": "09:00",
        "status": "Pending", "repeat": "Once", "remActive": False
    })
    assert created.status_code == 200
    task_id = created.json["id"]
    alarm_url = f"/api/alarms/task/{task_id}"
    linked = client.patch(alarm_url, json={"action": "edit", "time": "30m before", "enabled": True})
    assert linked.status_code == 200
    assert linked.json["enabled"] is True
    assert linked.json["startTime"] == "09:00"
    assert client.patch(f"/api/tasks/{task_id}", json={"title": "Lab report"}).status_code == 200
    task = client.get("/api/state").json["tasks"][0]
    assert task["remActive"] is True and task["rem"] == "30m before"
    assert client.get("/api/alarms").json["alarms"][0]["title"] == "Lab report"
    assert client.patch(alarm_url, json={"action": "toggle", "enabled": False}).status_code == 200
    assert client.get("/api/state").json["tasks"][0]["remActive"] is False
    assert client.patch(alarm_url, json={"action": "edit", "time": "invalid", "enabled": True}).status_code == 400
    assert client.patch(f"/api/tasks/{task_id}", json={"status": "Completed"}).status_code == 200
    assert client.get("/api/alarms").json["alarms"] == []
