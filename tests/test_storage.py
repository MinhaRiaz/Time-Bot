import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models import TaskCompletionHistory


class TestConfig(Config):
    TESTING = True
    AUTH_DISABLED_FOR_TESTS = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


@pytest.fixture
def client():
    app = create_app(TestConfig)
    with app.test_client() as client:
        yield client
    with app.app_context():
        db.drop_all()


def test_task_lifecycle(client):
    task = {"id": 1, "title": "Review DBMS", "cat": "Study",
            "priority": "High", "status": "Pending", "dur": "90 min"}
    assert client.put("/api/state/tasks", json=[task]).status_code == 200
    assert client.get("/api/state").json["tasks"][0]["title"] == "Review DBMS"
    task["status"] = "Completed"
    assert client.put("/api/state/tasks", json=[task]).status_code == 200
    assert client.get("/api/state").json["tasks"][0]["status"] == "Completed"
    assert TaskCompletionHistory.query.filter_by(status="Completed").count() == 1
    assert client.put("/api/state/tasks", json=[]).status_code == 200
    assert client.get("/api/state").json["tasks"] == []


def test_reminders_schedule_and_preferences(client):
    reminder = {"id": 42, "title": "Drink water", "time": "3:30 PM",
                "freq": "Daily", "enabled": True}
    schedule = {"Mon": [{"title": "Class", "time": "9:00 AM",
                         "tag": "University", "done": False}]}
    for key, value in (("reminders", [reminder]), ("schedules", schedule),
                       ("profile", {"name": "Alex", "role": "Student"}),
                       ("glasses", 4), ("sundayReminder", False)):
        assert client.put("/api/state/" + key, json=value).status_code == 200
    state = client.get("/api/state").json
    assert state["reminders"][0]["title"] == "Drink water"
    assert state["schedules"]["Mon"][0]["title"] == "Class"
    assert state["profile"]["name"] == "Alex"
    assert state["glasses"] == 4
    assert state["sundayReminder"] is False


def test_invalid_write_rolls_back(client):
    assert client.put("/api/state/tasks", json=[{"id": 1, "title": ""}]).status_code == 400
    assert client.put("/api/state/glasses", json=99).status_code == 400
    assert client.put("/api/state/glasses", json=12).status_code == 200
    assert client.get("/api/state").json["glasses"] == 12
    assert client.put("/api/state/glasses", json=13).status_code == 400
    assert client.put("/api/state/unknown", json={}).status_code == 400
