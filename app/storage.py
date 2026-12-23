"""Persistence API for the interface. Time Bot currently uses one local user."""
from datetime import date, timedelta

from flask import Blueprint, request

from .extensions import db
from .models import (User, UserPreference, Task, TaskCompletionHistory,
                     Schedule, Activity, ActivityCompletion, Reminder, WellnessEntry)

storage = Blueprint("storage", __name__, url_prefix="/api")
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
PREFERENCES = {"routine", "sundayItems", "sundayReminder", "dashboardChecks", "wellnessDaily"}


def local_user():
    user = db.session.get(User, 1)
    if user is None:
        user = User(id=1)
        db.session.add(user)
        db.session.flush()
    return user


def read_state(user):
    result = {}
    # Return a profile only after it has been explicitly saved.
    prefs = UserPreference.query.filter_by(user_id=user.id).all()
    for pref in prefs:
        result[pref.key] = pref.value
    if UserPreference.query.filter_by(user_id=user.id, key="profileSaved").first():
        result["profile"] = {"name": user.name, "role": user.role}
    result.pop("profileSaved", None)
    tasks = Task.query.filter_by(user_id=user.id).order_by(Task.position).all()
    if tasks:
        result["tasks"] = [dict(t.details, id=t.id, title=t.title, cat=t.category,
                                status=t.status, priority=t.priority) for t in tasks]
    if UserPreference.query.filter_by(user_id=user.id, key="tasksInitialized").first():
        result.setdefault("tasks", [])
    result.pop("tasksInitialized", None)
    reminders = Reminder.query.filter_by(user_id=user.id).order_by(Reminder.position).all()
    if reminders:
        result["reminders"] = [dict(r.details, id=r.id, title=r.title, time=r.time,
                                   freq=r.frequency, enabled=r.enabled) for r in reminders]
    if UserPreference.query.filter_by(user_id=user.id, key="remindersInitialized").first():
        result.setdefault("reminders", [])
    result.pop("remindersInitialized", None)
    schedule = Schedule.query.filter_by(user_id=user.id).first()
    if schedule:
        from .activity_completion import activity_done
        monday = date.today() - timedelta(days=date.today().weekday())
        days = {day: [] for day in DAYS}
        for a in Activity.query.filter_by(schedule_id=schedule.id).order_by(Activity.position):
            days[a.day].append({"title": a.title, "time": a.time, "tag": a.category,
                "done": activity_done(a, monday + timedelta(days=DAYS.index(a.day)))})
        result["schedules"] = days
    entry = WellnessEntry.query.filter_by(user_id=user.id, kind="glasses").order_by(WellnessEntry.id.desc()).first()
    if entry:
        result["glasses"] = entry.value
    return result


def set_pref(user, key, value):
    pref = UserPreference.query.filter_by(user_id=user.id, key=key).first()
    if pref is None:
        pref = UserPreference(user_id=user.id, key=key)
        db.session.add(pref)
    pref.value = value


@storage.route("/tasks", methods=["POST"])
@storage.route("/tasks/<int:task_id>", methods=["PATCH"])
def save_individual_task(task_id=None):
    user = local_user()
    row = Task.query.filter_by(id=task_id, user_id=user.id).first() if task_id else None
    if task_id and row is None:
        return {"error": "Task not found."}, 404
    data = request.get_json(silent=True) or {}
    details = dict(row.details or {}) if row else {}
    allowed = {"title", "desc", "cat", "priority", "date", "time", "dur",
               "rem", "remActive", "repeat", "flex", "status", "dateKey"}
    details.update({k: v for k, v in data.items() if k in allowed})
    if not str(details.get("title", "")).strip():
        return {"error": "A task title is required."}, 400
    if type(details.get("remActive", False)) is not bool:
        return {"error": "Alarm enabled must be true or false."}, 400
    if row is None:
        row = Task(user_id=user.id, position=-1)
    old_status = row.status
    row.title = str(details["title"]).strip()[:200]
    row.category = str(details.get("cat", "Other"))[:40]
    row.priority = str(details.get("priority", "Medium"))[:20]
    row.status = str(details.get("status", "Pending"))[:40]
    row.due_date = str(details.get("date", ""))[:40]
    row.due_time = str(details.get("time", ""))[:40]
    row.duration = str(details.get("dur", ""))[:40]
    row.scheduling = str(details.get("flex", "Flexible"))[:20]
    row.details = details
    if details.get("remActive"):
        from .alarm_controls import validate_task_alarm
        try:
            validate_task_alarm(row, details)
        except ValueError as error:
            db.session.rollback()
            return {"error": str(error)}, 400
    db.session.add(row)
    db.session.flush()
    if old_status != row.status:
        db.session.add(TaskCompletionHistory(task_id=row.id, user_id=user.id, status=row.status))
    db.session.commit()
    return dict(details, id=row.id, title=row.title, cat=row.category,
                priority=row.priority, status=row.status)


@storage.get("/state")
def get_state():
    user = local_user()
    result = read_state(user)
    db.session.commit()
    return result


@storage.put("/state/<key>")
def save_state(key):
    value = request.get_json(silent=True)
    try:
        user = local_user()
        if key == "profile":
            if not isinstance(value, dict) or not isinstance(value.get("name"), str) or not value["name"].strip():
                raise ValueError("A name is required.")
            user.name = value["name"].strip()[:120]
            user.role = str(value.get("role") or user.role)[:160]
            set_pref(user, "profileSaved", True)
        elif key in PREFERENCES:
            set_pref(user, key, value)
        elif key in ("tasks", "reminders"):
            if not isinstance(value, list) or len(value) > 5000:
                raise ValueError("Expected a list of records.")
            if any(not isinstance(x, dict) or not str(x.get("title", "")).strip() for x in value):
                raise ValueError("Every record needs a title.")
            ids = [x.get("id") for x in value]
            if any(type(i) is not int or i < 1 or i > 2**63-1 for i in ids) or len(set(ids)) != len(ids):
                raise ValueError("Record IDs must be unique positive integers.")
            model = Task if key == "tasks" else Reminder
            existing = {x.id: x for x in model.query.filter_by(user_id=user.id)}
            for position, item in enumerate(value):
                row = existing.pop(item["id"], None)
                if row is None:
                    row = model(id=item["id"], user_id=user.id)
                    db.session.add(row)
                row.title = str(item["title"]).strip()[:200]
                row.position = position
                row.details = item
                if key == "tasks":
                    status = str(item.get("status", "Pending"))[:40]
                    if row.status != status:
                        db.session.add(TaskCompletionHistory(task_id=row.id, user_id=user.id, status=status))
                    row.status = status
                    row.category = str(item.get("cat", "Other"))[:40]
                    row.priority = str(item.get("priority", "Medium"))[:20]
                    row.due_date = str(item.get("date", ""))[:40]
                    row.due_time = str(item.get("time", ""))[:40]
                    row.duration = str(item.get("dur", ""))[:40]
                    row.scheduling = str(item.get("flex", "Flexible"))[:20]
                else:
                    row.time = str(item.get("time", ""))[:40]
                    row.frequency = str(item.get("freq", "Daily"))[:20]
                    row.enabled = bool(item.get("enabled", True))
            for row in existing.values():
                if key == "tasks":
                    TaskCompletionHistory.query.filter_by(task_id=row.id).update({"task_id": None})
                db.session.delete(row)
            set_pref(user, key + "Initialized", True)
        elif key == "schedules":
            if not isinstance(value, dict) or any(day not in DAYS or not isinstance(items, list) for day, items in value.items()):
                raise ValueError("Invalid weekly schedule.")
            schedule = Schedule.query.filter_by(user_id=user.id).first()
            if schedule is None:
                schedule = Schedule(user_id=user.id)
                db.session.add(schedule)
                db.session.flush()
            from .activity_completion import set_activity_done
            old_ids = [a.id for a in Activity.query.filter_by(schedule_id=schedule.id)]
            if old_ids:
                ActivityCompletion.query.filter(ActivityCompletion.activity_id.in_(old_ids)).delete(synchronize_session=False)
            Activity.query.filter_by(schedule_id=schedule.id).delete()
            monday = date.today() - timedelta(days=date.today().weekday())
            for day, items in value.items():
                for position, item in enumerate(items):
                    if not isinstance(item, dict) or not str(item.get("title", "")).strip():
                        raise ValueError("Activity title is required.")
                    activity = Activity(schedule_id=schedule.id, day=day,
                        title=str(item["title"])[:200], time=str(item.get("time", ""))[:40],
                        category=str(item.get("tag", "Personal"))[:40], done=False, position=position)
                    db.session.add(activity)
                    if item.get("done"):
                        db.session.flush()
                        set_activity_done(activity, monday + timedelta(days=DAYS.index(day)), True)
        elif key == "glasses":
            if type(value) is not int or not 0 <= value <= 12:
                raise ValueError("Hydration count must be between 0 and 12.")
            entry = WellnessEntry.query.filter_by(user_id=user.id, kind="glasses").order_by(WellnessEntry.id.desc()).first()
            if entry is None:
                entry = WellnessEntry(user_id=user.id, kind="glasses")
                db.session.add(entry)
            entry.value = value
        else:
            raise ValueError("Unknown storage key.")
        db.session.commit()
        return {"ok": True}
    except (ValueError, TypeError) as error:
        db.session.rollback()
        return {"error": str(error)}, 400
