from datetime import date, datetime, timedelta

import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models import RuleExecutionHistory, Reminder
from app.scheduling import propose
from app.storage import local_user


class TestConfig(Config):
    TESTING = True
    AUTH_DISABLED_FOR_TESTS = True
    AI_API_KEY = None
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


@pytest.fixture
def app():
    application = create_app(TestConfig)
    yield application
    with application.app_context():
        db.drop_all()


def test_rules_and_recurrence(app):
    client = app.test_client()
    task = {"id": 1, "title": "DBMS exam", "cat": "Study",
            "date": (date.today() + timedelta(days=1)).isoformat(),
            "status": "Pending", "priority": "Low", "repeat": "Daily",
            "rem": "9:00 AM"}
    assert client.put("/api/state/tasks", json=[task]).status_code == 200
    rules = client.post("/api/expert/evaluate").json["rules"]
    assert len(rules) == 30
    assert rules[0]["status"] == "Activated"
    assert rules[6]["status"] == "Activated"
    client.post("/api/expert/evaluate")
    with app.app_context():
        assert Reminder.query.count() == 1
        assert RuleExecutionHistory.query.count() == 60
    assert client.put("/api/expert/rules/R-01", json={"enabled": False}).status_code == 200
    assert client.post("/api/expert/evaluate").json["rules"][0]["status"] == "Disabled"


def test_viewing_or_toggling_rules_does_not_run_actions(app):
    client = app.test_client()
    client.put("/api/state/tasks", json=[{
        "id": 1, "title": "Daily practice", "cat": "Study", "status": "Pending",
        "date": date.today().isoformat(), "repeat": "Daily", "time": "9:00 AM"
    }])
    assert len(client.get("/api/expert").json["rules"]) == 30
    assert client.put("/api/expert/rules/R-01", json={"enabled": False}).status_code == 200
    with app.app_context():
        assert Reminder.query.count() == 0
        assert RuleExecutionHistory.query.count() == 0


def test_proposal_protects_commitments_and_requires_approval(app):
    client = app.test_client()
    client.put("/api/state/schedules", json={
        "Mon": [{"title": "Lecture", "time": "9:00 AM", "tag": "University"}]})
    with app.app_context():
        user = local_user()
        plan = propose(user.id, {"subject": "DBMS", "duration": 180,
                       "deadline": "2030-01-07"}, now=datetime(2030, 1, 7, 7))
    for slot in plan["slots"]:
        assert slot["minutes"] <= 90
        assert slot["start"] + slot["minutes"] <= 540 or slot["start"] >= 600
    assert not client.get("/api/state").json.get("tasks")
    assert client.post(f'/api/proposals/{plan["id"]}/accept').json["status"] == "Accepted"
    assert len(client.get("/api/state").json["tasks"]) == len(plan["slots"])
    assert client.post(f'/api/proposals/{plan["id"]}/accept').status_code == 400


def test_chat_fallback_and_report(app):
    client = app.test_client()
    response = client.post("/api/chat", json={"message": "DBMS exam tomorrow, 3 hours"})
    assert response.status_code == 200
    assert response.json["proposal"]["request"]["duration"] == 180
    proposal_id = response.json["proposal"]["id"]
    assert client.post(f"/api/proposals/{proposal_id}/reject").json["status"] == "Rejected"
    assert client.get("/api/report").status_code == 200


def test_chat_stays_on_topic_and_asks_only_for_missing_details(app):
    client = app.test_client()
    response = client.post("/api/chat", json={"message": "Plan a DBMS exam tomorrow"})
    assert response.json["clarification"]["field"] == "duration"
    assert "proposal" not in response.json
    response = client.post("/api/chat", json={
        "message": response.json["clarification"]["message"] + ", 2 hours"})
    assert response.json["proposal"]["request"]["duration"] == 120
    response = client.post("/api/chat", json={"message": "How can I focus while studying?"})
    assert "25 minutes" in response.json["reply"]
    response = client.post("/api/chat", json={"message": "How do I cook pasta for 20 minutes?"})
    assert "proposal" not in response.json
    assert "clarification" not in response.json
    assert "path" not in response.json


def test_multiarea_time_management_asks_questions_and_personalizes_plan(app):
    client = app.test_client()
    turns = []

    def send(message):
        response = client.post("/api/chat", json={"message": message, "history": turns})
        assert response.status_code == 200
        turns.extend([{"role": "user", "content": message},
                      {"role": "assistant", "content": response.json["reply"]}])
        del turns[:-8]
        return response.json

    first = send("I don't understand how to manage time for study, breaks, health, exercise, and phone use.")
    assert "wake up" in first["reply"]
    assert "offer_schedule" not in first

    second = send("I wake at 6:30 AM, sleep at 10:30 PM, and have classes from 9 to 2.")
    assert "deadline" in second["reply"]

    third = send("Biology exam tomorrow; I need 2 hours a day.")
    assert "phone habit" in third["reply"]

    final = send("I need short breaks, my phone distracts me, and I want a 30-minute walk.")
    assert "Biology preparation" in final["reply"]
    assert "Do Not Disturb" in final["reply"]
    assert "5-minute breaks" in final["reply"]
    assert final["offer_schedule"] == {
        "subject": "Biology preparation", "kind": "study",
        "suggested_minutes": 120, "deadline": (date.today() + timedelta(days=1)).isoformat()
    }


def test_multiarea_time_management_supports_roman_urdu(app):
    client = app.test_client()
    result = client.post("/api/chat", json={"message":
        "mujhy smjh nahi arahi kaisy time manage kro study break health exercise phone use"}).json
    assert "andaza lagane" in result["reply"]
    assert "schedule mein protect karun" in result["reply"]


def test_proposal_does_not_run_recurring_actions(app):
    client = app.test_client()
    client.put("/api/state/tasks", json=[{
        "id": 1, "title": "Daily practice", "cat": "Study", "status": "Pending",
        "date": date.today().isoformat(), "repeat": "Daily", "time": "9:00 AM"
    }])
    assert client.post("/api/chat", json={"message": "DBMS exam tomorrow, 3 hours"}).status_code == 200
    with app.app_context():
        assert Reminder.query.count() == 0
        assert RuleExecutionHistory.query.count() == 0


def test_issue_support_and_approved_wellness_schedule(app):
    client = app.test_client()
    result = client.post("/api/chat", json={"message": "I have a headache and feel tired"}).json
    assert result["offer_schedule"]["kind"] == "wellness"
    assert "Would you like" in result["reply"]
    assert not client.get("/api/state").json.get("tasks")
    deadline = (date.today() + timedelta(days=1)).isoformat()
    plan = client.post("/api/proposals", json={
        "subject": "Quiet rest", "kind": "wellness", "duration": 20, "deadline": deadline
    })
    assert plan.status_code == 201
    assert plan.json["slots"]
    assert not client.get("/api/state").json.get("tasks")
    assert client.post(f'/api/proposals/{plan.json["id"]}/accept').status_code == 200
    tasks = client.get("/api/state").json["tasks"]
    assert all(t["cat"] == "Health" and t["title"] == "Quiet rest" for t in tasks)
    week = client.get("/api/calendar/week", query_string={"date": plan.json["slots"][0]["date"]}).json
    assert any(item["title"] == "Quiet rest" for items in week["days"].values() for item in items)


def test_urgent_support_and_general_issue(app):
    client = app.test_client()
    urgent = client.post("/api/chat", json={"message": "I cannot breathe"}).json
    assert "emergency" in urgent["reply"]
    assert "offer_schedule" not in urgent
    general = client.post("/api/chat", json={"message": "My laptop is not working"}).json
    assert general["offer_schedule"]["kind"] == "personal"
    assert client.post("/api/proposals", json={
        "subject": "Rest", "kind": "invalid", "duration": 20,
        "deadline": date.today().isoformat()
    }).status_code == 400


def test_contextual_support_and_examples(app):
    client = app.test_client()
    first = client.post("/api/chat", json={"message": "I can't focus while studying"}).json
    assert "25 minutes" in first["reply"]
    history = [{"role": "user", "content": "I can't focus while studying"},
               {"role": "assistant", "content": first["reply"]}]
    followup = client.post("/api/chat", json={"message": "That didn't work", "history": history}).json
    assert "five or ten minutes" in followup["reply"]
    assert "offer_schedule" not in followup
    why = client.post("/api/chat", json={"message": "Why?", "history": history}).json
    assert "Switching between tasks" in why["reply"]
    concept = client.post("/api/chat", json={"message": "What is the difference between a primary key and a foreign key?"}).json
    assert "Customers.CustomerID" in concept["reply"]
    assert "offer_schedule" not in concept


def test_history_is_bounded_and_explicit_plans_still_work(app):
    from app.conversation import clean_history
    assert len(clean_history([{"role": "user", "content": "x" * 2000}] * 20)) == 8
    assert len(clean_history([{"role": "system", "content": "bad"},
                              {"role": "user", "content": "x" * 2000}])[0]["content"]) == 1000
    client = app.test_client()
    result = client.post("/api/chat", json={"message": "Plan a DBMS exam tomorrow, 2 hours"}).json
    assert result["proposal"]["request"]["duration"] == 120


def test_spelling_and_time_limited_followup(app):
    client = app.test_client()
    result = client.post("/api/chat", json={"message": "I cant focous"}).json
    assert "25 minutes" in result["reply"]
    result = client.post("/api/chat", json={"message": "I have only 10 minutes",
        "history": [{"role": "user", "content": "I cannot focus"}]}).json
    assert "10 minutes" in result["reply"] and "notifications" in result["reply"]
    assert "offer_schedule" not in result
    result = client.post("/api/chat", json={"message": "mujhe sar dard hai"}).json
    assert "headache" in result["reply"]
