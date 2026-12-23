"""The Today dashboard and its individual completion controls."""
from datetime import date

from flask import Blueprint, request

from .expert import due_date
from .activity_completion import activity_done, set_activity_done
from .extensions import db
from .models import Activity, Schedule, Task, TaskCompletionHistory
from .storage import DAYS, local_user

today_api = Blueprint("today_api", __name__, url_prefix="/api/today")


def is_today(task, day):
    due = due_date(task)
    return due == day if due else day == date.today() and (task.details or {}).get("dateKey") == "today"


def build_today_items(user, day):
    tasks = Task.query.filter_by(user_id=user.id).all()
    items = [dict(id=t.id, kind="task", title=t.title, time=t.due_time,
                  tag=t.category, done=t.status == "Completed", date=day.isoformat())
             for t in tasks if is_today(t, day)]
    schedule = Schedule.query.filter_by(user_id=user.id).first()
    if schedule:
        activities = Activity.query.filter_by(schedule_id=schedule.id, day=DAYS[day.weekday()]).all()
        items.extend(dict(id=a.id, kind="activity", title=a.title, time=a.time,
                          tag=a.category, done=activity_done(a, day), date=day.isoformat()) for a in activities)
    return items


def set_task_completion(item, user, done):
    if (item.status == "Completed") == done:
        return
    details = dict(item.details or {})
    if done:
        details["previousStatus"] = item.status
        item.status = "Completed"
    else:
        previous = details.pop("previousStatus", "Pending")
        item.status = previous if previous != "Completed" else "Pending"
    item.details = details
    db.session.add(TaskCompletionHistory(task_id=item.id, user_id=user.id, status=item.status))


@today_api.get("")
def today_items():
    user = local_user()
    day = date.today()
    items = build_today_items(user, day)
    db.session.commit()
    return {"date": day.isoformat(), "items": items}


@today_api.patch("/<kind>/<int:item_id>")
def complete_today_item(kind, item_id):
    user = local_user()
    data = request.get_json(silent=True) or {}
    if type(data.get("done")) is not bool:
        return {"error": "Completion must be true or false."}, 400
    done = data["done"]
    if kind == "task":
        item = Task.query.filter_by(id=item_id, user_id=user.id).first()
        if not item or not is_today(item, date.today()):
            return {"error": "Today's task was not found."}, 404
        set_task_completion(item, user, done)
    elif kind == "activity":
        schedule = Schedule.query.filter_by(user_id=user.id).first()
        item = Activity.query.filter_by(id=item_id, schedule_id=schedule.id,
            day=DAYS[date.today().weekday()]).first() if schedule else None
        if not item:
            return {"error": "Today's activity was not found."}, 404
        set_activity_done(item, date.today(), done)
    else:
        return {"error": "Unknown item type."}, 404
    db.session.commit()
    return {"ok": True}
