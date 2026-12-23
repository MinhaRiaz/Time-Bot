"""Shared weekly schedule and individual activity edits."""
from datetime import date, timedelta

from flask import Blueprint, request

from .extensions import db
from .models import Activity, ActivityCompletion, Schedule, Task, TaskCompletionHistory, Reminder
from .activity_completion import set_activity_done
from .storage import DAYS, local_user
from .today import build_today_items, set_task_completion

calendar_api = Blueprint("calendar_api", __name__, url_prefix="/api/calendar")
CATEGORIES = ("University", "Study", "Assignments", "Personal", "Meals", "Exercise", "Breaks", "Sleep", "Health", "Other")


@calendar_api.get("/week")
def calendar_week():
    user = local_user()
    today = date.today()
    try:
        selected = date.fromisoformat(request.args.get("date", today.isoformat()))
        if request.args.get("task"):
            from .expert import due_date
            task = Task.query.filter_by(id=request.args.get("task", type=int), user_id=user.id).first()
            if not task or not due_date(task):
                return {"error": "Task date not found."}, 404
            selected = due_date(task)
    except ValueError:
        return {"error": "Use a date in YYYY-MM-DD format."}, 400
    monday = selected - timedelta(days=selected.weekday())
    days = {}
    for offset in range(7):
        day = monday + timedelta(days=offset)
        days[day.isoformat()] = build_today_items(user, day)
    db.session.commit()
    return {"today": today.isoformat(), "selected": selected.isoformat(), "days": days}


def activity_fields(data):
    title = str(data.get("title", "")).strip()
    day = data.get("day")
    time = str(data.get("time", "")).strip()
    tag = data.get("tag", "Personal")
    from .scheduling import minutes
    if not title or len(title) > 200 or day not in DAYS or minutes(time) is None or tag not in CATEGORIES:
        raise ValueError("Enter a title, weekday, valid time and category.")
    return title, day, time, tag


@calendar_api.post("/activity")
def add_activity():
    try:
        title, day, time, tag = activity_fields(request.get_json(silent=True) or {})
    except ValueError as error:
        return {"error": str(error)}, 400
    user = local_user()
    schedule = Schedule.query.filter_by(user_id=user.id).first()
    if not schedule:
        schedule = Schedule(user_id=user.id)
        db.session.add(schedule)
        db.session.flush()
    row = Activity(schedule_id=schedule.id, day=day, title=title, time=time, category=tag, done=False)
    db.session.add(row)
    db.session.commit()
    return {"id": row.id}, 201


def find_activity(user, item_id):
    schedule = Schedule.query.filter_by(user_id=user.id).first()
    return Activity.query.filter_by(id=item_id, schedule_id=schedule.id).first() if schedule else None


@calendar_api.patch("/<kind>/<int:item_id>")
def edit_calendar_item(kind, item_id):
    user = local_user()
    data = request.get_json(silent=True) or {}
    if kind == "activity":
        row = find_activity(user, item_id)
        if not row:
            return {"error": "Activity not found."}, 404
        if "done" in data and type(data["done"]) is bool:
            try:
                day = date.fromisoformat(data.get("date", ""))
            except (TypeError, ValueError):
                return {"error": "A schedule date is required."}, 400
            if DAYS[day.weekday()] != row.day:
                return {"error": "This activity is scheduled on a different day."}, 400
            set_activity_done(row, day, data["done"])
        else:
            try:
                row.title, row.day, row.time, row.category = activity_fields(data)
            except ValueError as error:
                return {"error": str(error)}, 400
    elif kind == "task":
        row = Task.query.filter_by(id=item_id, user_id=user.id).first()
        if not row:
            return {"error": "Task not found."}, 404
        if type(data.get("done")) is not bool:
            return {"error": "Completion must be true or false."}, 400
        set_task_completion(row, user, data["done"])
    else:
        return {"error": "Unknown schedule item."}, 404
    db.session.commit()
    return {"ok": True}


@calendar_api.delete("/activity/<int:item_id>")
def delete_activity(item_id):
    row = find_activity(local_user(), item_id)
    if not row:
        return {"error": "Activity not found."}, 404
    ActivityCompletion.query.filter_by(activity_id=row.id).delete()
    db.session.delete(row)
    db.session.commit()
    return {"ok": True}


@calendar_api.delete("/task/<int:item_id>")
def delete_task(item_id):
    user = local_user()
    row = Task.query.filter_by(id=item_id, user_id=user.id).first()
    if not row:
        return {"error": "Task not found."}, 404
    TaskCompletionHistory.query.filter_by(task_id=row.id).update({"task_id": None})
    for reminder in Reminder.query.filter_by(user_id=user.id).all():
        if (reminder.details or {}).get("taskId") == row.id:
            db.session.delete(reminder)
    db.session.delete(row)
    db.session.commit()
    return {"ok": True}
