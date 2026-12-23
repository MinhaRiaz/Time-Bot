from app import create_app
from app.config import Config
import pytest


class ScreenTestConfig(Config):
    TESTING = True
    AUTH_DISABLED_FOR_TESTS = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SECRET_KEY = "test-only"


def test_home_page():
    client = create_app(ScreenTestConfig).test_client()
    response = client.get("/")
    assert response.status_code == 200
    assert b"Time Bot" in response.data


def test_health_endpoint():
    client = create_app(ScreenTestConfig).test_client()
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "application": "Time Bot"}


@pytest.mark.parametrize("path", [
    "/dashboard", "/setup", "/tasks", "/planner", "/chat",
    "/schedule/proposal", "/wellness", "/progress", "/reminders",
    "/profile", "/expert",
])
def test_stitch_screen_loads(path):
    response = create_app(ScreenTestConfig).test_client().get(path)
    assert response.status_code == 200
    assert b"/static/css/timebot.css" in response.data
    assert b"/static/js/icons.js" in response.data


@pytest.mark.parametrize("path", [
    "/static/css/timebot.css", "/static/css/interface.css",
    "/static/js/seed.js", "/static/js/state.js",
    "/static/js/icons.js", "/static/js/interface.js",
])
def test_interface_assets_load(path):
    assert create_app(ScreenTestConfig).test_client().get(path).status_code == 200

