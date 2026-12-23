import re

from app import create_app
from app.config import Config
from app.extensions import db
from app.models import LocalAccount, User


class AuthTestConfig(Config):
    TESTING = True
    SECRET_KEY = "test-only"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


def token(response):
    return re.search(rb'name="csrf" value="([^"]+)"', response.data).group(1).decode()


def test_local_account_flow():
    app = create_app(AuthTestConfig)
    client = app.test_client()
    assert b"Make room for a balanced day" in client.get("/").data
    assert client.get("/tasks").status_code == 302
    assert client.get("/api/state").status_code == 401
    signup = client.get("/signup")
    fields = {"name": "Alex", "email": "alex@example.com", "password": "long-password"}
    assert b"session expired" in client.post("/signup", data=fields).data
    response = client.post("/signup", data=dict(fields, csrf=token(signup)))
    assert response.status_code == 302 and response.location.endswith("/setup")
    assert client.get("/dashboard").status_code == 200
    assert client.get("/api/state").json["profile"]["name"] == "Alex"
    # Legacy routine data must not replace the saved profile.
    assert client.put("/api/state/routine", json=["Minha Tariq"]).status_code == 200
    assert client.get("/api/state").json["profile"]["name"] == "Alex"
    with app.app_context():
        account = db.session.get(LocalAccount, 1)
        assert account.password_hash != fields["password"]
        assert db.session.get(User, 1).name == "Alex"
    csrf = client.get("/api/session").json["csrf"]
    assert client.post("/logout", data={"csrf": csrf}).status_code == 302
    assert client.get("/api/state").status_code == 401
    login = client.get("/login")
    assert b"incorrect" in client.post("/login", data={
        "email": fields["email"], "password": "wrong", "csrf": token(login)}).data
    response = client.post("/login", data={"email": fields["email"],
        "password": fields["password"], "csrf": token(login), "remember": "yes"})
    assert response.status_code == 302 and response.location.endswith("/dashboard")
    with client.session_transaction() as session:
        assert session.permanent
    assert client.get("/api/state").json["profile"]["name"] == "Alex"
    assert client.get("/signup").status_code == 302
