from flask import Flask, render_template
from sqlalchemy import text
from threading import Lock

from .config import Config
from .extensions import db, migrate


def create_app(config_class=Config):
    """Create and configure the Time Bot Flask application."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)
    if app.config.get("VERCEL") and not app.config["SQLALCHEMY_DATABASE_URI"].startswith(
        ("postgresql://", "postgresql+psycopg://")
    ):
        raise RuntimeError("Set DATABASE_URL to a hosted PostgreSQL connection string on Vercel.")
    if app.config.get("TIMEBOT_PRODUCTION"):
        if len(app.config.get("SECRET_KEY") or "") < 32:
            raise RuntimeError("Set a random SECRET_KEY of at least 32 characters.")
        if len(app.config.get("SIGNUP_TOKEN") or "") < 32:
            raise RuntimeError("Set a random TIMEBOT_SIGNUP_TOKEN of at least 32 characters.")
    from .auth import auth, session_secret
    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = session_secret(app.instance_path)
    app.config.setdefault("SESSION_COOKIE_SAMESITE", "Lax")
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    db.init_app(app)
    migrate.init_app(app, db)
    from . import models
    from .storage import storage
    app.register_blueprint(storage)
    from .intelligence import intelligence
    app.register_blueprint(intelligence)
    from .alarm_controls import alarm_controls
    app.register_blueprint(alarm_controls)
    from .today import today_api
    app.register_blueprint(today_api)
    from .calendar import calendar_api
    app.register_blueprint(calendar_api)
    app.register_blueprint(auth)
    if app.config.get("VERCEL"):
        schema_ready = False
        schema_lock = Lock()

        @app.before_request
        def initialize_hosted_schema():
            nonlocal schema_ready
            if not schema_ready:
                with schema_lock:
                    if not schema_ready:
                        # Serialize first-time schema creation across function instances.
                        with db.engine.begin() as connection:
                            connection.execute(text("SELECT pg_advisory_xact_lock(73194628)"))
                            db.metadata.create_all(bind=connection)
                        schema_ready = True
    else:
        with app.app_context():
            db.create_all()
            from .activity_completion import migrate_legacy_completions
            migrate_legacy_completions()

    screens = {
        "/dashboard": "dashboard",
        "/setup": "setup",
        "/tasks": "tasks",
        "/planner": "planner",
        "/chat": "chat",
        "/schedule/proposal": "proposal",
        "/wellness": "wellness",
        "/progress": "progress",
        "/reminders": "reminders",
        "/profile": "profile",
        "/expert": "expert",
    }

    def screen_view(screen):
        def view():
            if screen == "dashboard":
                from datetime import date
                from .storage import local_user
                from .today import build_today_items
                user = local_user()
                items = build_today_items(user, date.today())
                db.session.commit()
                return render_template("screens/dashboard.html", initial_items=items,
                    completed=sum(item["done"] for item in items), total=len(items))
            return render_template(f"screens/{screen}.html")
        return view

    for path, screen in screens.items():
        app.add_url_rule(path, endpoint=screen, view_func=screen_view(screen))

    @app.get("/health")
    def health():
        return {"status": "ok", "application": "Time Bot"}

    return app

