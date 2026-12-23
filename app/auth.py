"""Local account access for the existing single-user installation."""
import hmac
import os
import secrets
from pathlib import Path

from flask import Blueprint, current_app, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db
from .models import LocalAccount
from .storage import local_user

auth = Blueprint("auth", __name__)


def session_secret(instance_path):
    path = Path(instance_path) / ".session-key"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return path.read_text(encoding="utf-8").strip()
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        key = secrets.token_hex(32)
        handle.write(key)
    return key


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def valid_csrf():
    return bool(session.get("csrf") and hmac.compare_digest(
        session["csrf"], request.form.get("csrf", "")))


@auth.before_app_request
def require_login():
    if current_app.config.get("AUTH_DISABLED_FOR_TESTS") and current_app.testing:
        return None
    if request.endpoint in {"static", "auth.welcome", "auth.login", "auth.signup", "health"}:
        return None
    if session.get("account_id") == 1:
        return None
    if request.path.startswith("/api/"):
        return {"error": "Please log in to continue."}, 401
    return redirect(url_for("auth.welcome"))


@auth.route("/")
@auth.route("/welcome")
def welcome():
    if session.get("account_id") == 1:
        return redirect(url_for("dashboard"))
    return render_template("auth/welcome.html", has_account=db.session.get(LocalAccount, 1) is not None)


@auth.route("/login", methods=["GET", "POST"])
def login():
    if session.get("account_id") == 1:
        return redirect(url_for("dashboard"))
    error = None
    if request.method == "POST":
        account = db.session.get(LocalAccount, 1)
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not valid_csrf():
            error = "Your session expired. Please try again."
        elif not account or email != account.email or not check_password_hash(account.password_hash, password):
            error = "Email or password is incorrect."
        else:
            session.clear()
            session["account_id"] = 1
            session.permanent = request.form.get("remember") == "yes"
            return redirect(url_for("dashboard"))
    return render_template("auth/form.html", mode="login", error=error, csrf=csrf_token())


@auth.route("/signup", methods=["GET", "POST"])
def signup():
    if db.session.get(LocalAccount, 1):
        return redirect(url_for("auth.login"))
    error = None
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        name = request.form.get("name", "").strip()
        if not valid_csrf():
            error = "Your session expired. Please try again."
        elif not name or len(name) > 120 or "@" not in email or len(email) > 254 or len(password) < 8:
            error = "Enter your name, a valid email and a password of at least 8 characters."
        elif current_app.config.get("SIGNUP_TOKEN") and not hmac.compare_digest(
            request.form.get("signup_token", "").encode(), current_app.config["SIGNUP_TOKEN"].encode()
        ):
            error = "The setup code is incorrect."
        else:
            db.session.add(LocalAccount(id=1, email=email, password_hash=generate_password_hash(password)))
            user = local_user()
            user.name = name
            from .storage import set_pref
            set_pref(user, "profileSaved", True)
            db.session.commit()
            session.clear()
            session["account_id"] = 1
            return redirect(url_for("setup"))
    return render_template("auth/form.html", mode="signup", error=error, csrf=csrf_token())


@auth.post("/logout")
def logout():
    if not valid_csrf():
        return {"error": "Your session expired. Please log in again."}, 400
    session.clear()
    return redirect(url_for("auth.welcome"))


@auth.get("/api/session")
def session_info():
    return {"csrf": csrf_token()}
