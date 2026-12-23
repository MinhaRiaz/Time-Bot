"""Individual alarm controls for the reminders screen."""
from time import time_ns

from flask import Blueprint, request

from .extensions import db
from .models import Reminder, Task
from .scheduling import minutes
from .storage import local_user

alarm_controls = Blueprint("alarm_controls", __name__, url_prefix="/api/alarms")


def serialize(row, kind):
    if kind == "task":
        data = row.details or {}
        return dict(id=row.id, source="Task", title=row.title, time=data.get("rem", ""),
                    freq=data.get("repeat", "Once"), enabled=bool(data.get("remActive")),
                    detail=row.due_date, startTime=row.due_time,
                    snoozedUntil=data.get("alarmSnoozedUntil"))
    return dict(row.details or {}, id=row.id, source="Reminder", title=row.title,
                time=row.time, freq=row.frequency, enabled=row.enabled)


def validate_task_alarm(row, details):
    from .expert import due_date
    from .reminder_delivery import task_alarm_time
    probe = type("Alarm", (), {"details": details, "due_time": row.due_time})()
    if task_alarm_time(probe)[0] is None:
        raise ValueError("Enter a clock time or an offset such as 30m before a valid task start.")
    if due_date(row) is None:
        raise ValueError("Set a valid date on the task before enabling its alarm.")


@alarm_controls.get("")
def list_alarms():
    user = local_user()
    tasks = Task.query.filter_by(user_id=user.id).all()
    ids = {task.id for task in tasks}
    reminders = Reminder.query.filter_by(user_id=user.id).order_by(Reminder.position).all()
    result = [serialize(r, "reminder") for r in reminders if (r.details or {}).get("taskId") not in ids]
    result.extend(serialize(t, "task") for t in tasks if t.status != "Completed")
    db.session.commit()
    return {"alarms": result}


def validate_reminder(data):
    title = str(data.get("title", "")).strip()
    time = str(data.get("time", "")).strip()
    freq = data.get("freq")
    days = data.get("weekdays", [])
    if not title or len(title) > 200 or minutes(time) is None:
        raise ValueError("Enter a title and a valid alarm time.")
    if freq not in ("Daily", "Weekly", "Custom"):
        raise ValueError("Choose a valid frequency.")
    if not isinstance(days, list) or any(type(d) is not int or not 0 <= d <= 6 for d in days):
        raise ValueError("Choose valid days.")
    days = sorted(set(days))
    if freq == "Weekly" and len(days) != 1 or freq == "Custom" and not days:
        raise ValueError("Select the day or days for this reminder.")
    return title, time, freq, days


@alarm_controls.post("")
def create_alarm():
    data = request.get_json(silent=True) or {}
    try:
        title, time, freq, days = validate_reminder(data)
    except ValueError as error:
        return {"error": str(error)}, 400
    user = local_user()
    row = Reminder(id=time_ns() // 1000, user_id=user.id, title=title, time=time,
                   frequency=freq, enabled=True, position=0,
                   details={"weekdays": days, "weekday": days[0] if days else 6})
    db.session.add(row)
    db.session.commit()
    return serialize(row, "reminder"), 201


@alarm_controls.patch("/<kind>/<int:alarm_id>")
def update_alarm(kind, alarm_id):
    user = local_user()
    model = {"task": Task, "reminder": Reminder}.get(kind)
    row = model.query.filter_by(id=alarm_id, user_id=user.id).first() if model else None
    if not row:
        return {"error": "Alarm not found."}, 404
    data = request.get_json(silent=True) or {}
    details = dict(row.details or {})
    action = data.get("action")
    if action == "toggle" and type(data.get("enabled")) is bool:
        if kind == "task":
            if data["enabled"]:
                try:
                    validate_task_alarm(row, details)
                except ValueError as error:
                    return {"error": str(error)}, 400
            details["remActive"] = data["enabled"]
            row.details = details
        else:
            if data["enabled"] and row.frequency == "Custom":
                from .reminder_delivery import reminder_days
                if not reminder_days(details, "Custom"):
                    return {"error": "Edit this reminder and select its days first."}, 400
            row.enabled = data["enabled"]
    elif action in ("snooze", "unsnooze"):
        from time import time
        key = "alarmSnoozedUntil" if kind == "task" else "snoozedUntil"
        if action == "snooze":
            if kind == "task":
                try:
                    validate_task_alarm(row, details)
                except ValueError as error:
                    return {"error": str(error)}, 400
            details[key] = int(time() * 1000) + 15 * 60 * 1000
            if kind == "task":
                details["remActive"] = True
            else:
                row.enabled = True
        else:
            details.pop(key, None)
        row.details = details
    elif action == "edit":
        if kind == "task":
            value = str(data.get("time", "")).strip()
            details["rem"] = value
            if "enabled" in data:
                if type(data["enabled"]) is not bool:
                    return {"error": "Alarm enabled must be true or false."}, 400
                details["remActive"] = data["enabled"]
            if details.get("remActive"):
                try:
                    validate_task_alarm(row, details)
                except ValueError as error:
                    return {"error": str(error)}, 400
        else:
            try:
                title, time, freq, days = validate_reminder(data)
            except ValueError as error:
                return {"error": str(error)}, 400
            row.title, row.time, row.frequency = title, time, freq
            names = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
            details.update(weekdays=days, weekday=days[0] if days else 6,
                           detail="Every day" if freq == "Daily" else ", ".join(names[d] for d in days))
        row.details = details
    else:
        return {"error": "Invalid alarm action."}, 400
    db.session.commit()
    return serialize(row, kind)


@alarm_controls.delete("/reminder/<int:alarm_id>")
def delete_alarm(alarm_id):
    user = local_user()
    row = Reminder.query.filter_by(id=alarm_id, user_id=user.id).first()
    if not row:
        return {"error": "Reminder not found."}, 404
    db.session.delete(row)
    db.session.commit()
    return {"ok": True}
