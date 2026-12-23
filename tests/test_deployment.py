import re

import pytest

from app import create_app
from app.config import Config


class DeploymentTestConfig(Config):
    TESTING = True
    TIMEBOT_PRODUCTION = True
    SECRET_KEY = "s" * 64
    SIGNUP_TOKEN = "t" * 64
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


def test_production_requires_secrets():
    class MissingSecrets(DeploymentTestConfig):
        SECRET_KEY = ""

    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app(MissingSecrets)


def test_owner_setup_code():
    client = create_app(DeploymentTestConfig).test_client()
    response = client.get("/signup")
    csrf = re.search(rb'name="csrf" value="([^"]+)"', response.data).group(1).decode()
    fields = {"name": "Owner", "email": "owner@example.com", "password": "long-password",
              "csrf": csrf, "signup_token": "wrong"}
    assert b"setup code is incorrect" in client.post("/signup", data=fields).data
    fields["signup_token"] = DeploymentTestConfig.SIGNUP_TOKEN
    assert client.post("/signup", data=fields).status_code == 302
