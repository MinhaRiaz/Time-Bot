"""Explainable forward rule evaluation over the local knowledge base."""
from datetime import date, datetime, timedelta, timezone

from .extensions import db
from .models import Task, Activity, Schedule, Reminder, RuleDefinition, RuleExecutionHistory, UserPreference
from .rules_extended import EXTENDED_RULES, extended_conditions

RULES = {
    "R-01": ("An exam is tomorrow", "Raise exam preparation priority"),
    "R-02": ("An assignment is due within three days", "Raise assignment priority"),
    "R-03": ("Continuous study exceeds 90 minutes", "Split study with a break"),
    "R-04": ("Requested work exceeds available time", "Report overload and flexible alternatives"),
    "R-05": ("An activity is fixed", "Protect the commitment"),
    "R-06": ("A task is overdue", "Find future slots for review"),
    "R-07": ("An activity repeats", "Identify recurrence for reminders"),
    "R-08": ("Sleep is protected", "Exclude sleep from available slots"),
}
RULES.update({key: (condition, action) for key, (condition, action, _) in EXTENDED_RULES.items()})
CORE_GROUPS = {
    "R-01": "Deadlines", "R-02": "Deadlines", "R-03": "Workload", "R-04": "Workload",
    "R-05": "Schedule", "R-06": "Schedule", "R-07": "Reminders", "R-08": "Wellness",
}


def knowledge(user_id):
    tasks = Task.query.filter_by(user_id=user_id).all()
    schedule = Schedule.query.filter_by(user_id=user_id).first()
    activities = Activity.query.filter_by(schedule_id=schedule.id).all() if schedule else []
    return tasks, activities


def due_date(task):
    text = task.due_date or ""
    for fmt in ("%Y-%m-%d", "%b %d", "%B %d"):
        try:
            parsed = datetime.strptime(text, fmt).date()
            return parsed if fmt == "%Y-%m-%d" else parsed.replace(year=date.today().year)
        except ValueError:
            pass
    return None


def evaluate(user_id, request=None, available_minutes=None, preview=False):
    request = request or {}
    tasks, activities = knowledge(user_id)
    today = date.today()
    active = [t for t in tasks if t.status != "Completed"]
    exam = [t.title for t in active if "exam" in t.title.lower()
            and due_date(t) == today + timedelta(days=1)]
    assignments = [t.title for t in active if t.category == "Assignments"
                   and due_date(t) and 0 <= (due_date(t) - today).days <= 3]
    missed = [t.title for t in active if t.status == "Overdue"
              or (due_date(t) and due_date(t) < today)]
    fixed = [a.title for a in activities if a.category in ("University", "Meals", "Sleep")]
    fixed += [t.title for t in active if t.scheduling == "Fixed"]
    recurring = [t.title for t in tasks if t.details.get("repeat", "Once") != "Once"]
    minutes = int(request.get("duration", 0))
    routine = UserPreference.query.filter_by(user_id=user_id, key="routine").first()
    fields = routine.value if routine and isinstance(routine.value, list) else []
    try:
        wake = datetime.strptime(fields[3], "%H:%M")
        sleep = datetime.strptime(fields[4], "%H:%M")
        sleep_minutes = ((wake.hour * 60 + wake.minute) - (sleep.hour * 60 + sleep.minute)) % 1440
    except (IndexError, TypeError, ValueError):
        sleep_minutes = 510
    conditions = {
        "R-01": (bool(exam) or bool(request.get("exam_tomorrow")), exam or request.get("subject", "")),
        "R-02": (bool(assignments), assignments),
        "R-03": (minutes > 90, f"{minutes} minutes requested"),
        "R-04": (available_minutes is not None and minutes > available_minutes,
                 f"{available_minutes} minutes available"),
        "R-05": (bool(fixed), fixed),
        "R-06": (bool(missed), missed),
        "R-07": (bool(recurring), recurring),
        "R-08": (sleep_minutes < 480, f"Only {sleep_minutes} minutes of sleep planned"),
    }
    reminders = Reminder.query.filter_by(user_id=user_id).all()
    conditions.update(extended_conditions(tasks, activities, fields, reminders, today, due_date))
    results = []
    for rule_id, (condition, action) in RULES.items():
        definition = db.session.get(RuleDefinition, rule_id)
        if definition is None and not preview:
            definition = RuleDefinition(id=rule_id, description=condition, enabled=True)
            db.session.add(definition)
            db.session.flush()
        triggered, evidence = conditions[rule_id]
        status = "Disabled" if definition and not definition.enabled else "Activated" if triggered else "Not Triggered"
        if not preview and status == "Activated" and rule_id == "R-07":
            from time import time_ns
            for task in tasks:
                repeat = task.details.get("repeat", "Once")
                if repeat not in ("Daily", "Weekly"):
                    continue
                title = task.title + " reminder"
                if not Reminder.query.filter_by(user_id=user_id, title=title).first():
                    db.session.add(Reminder(id=time_ns() // 1000, user_id=user_id,
                        title=title[:200], time=task.details.get("rem") or task.due_time,
                        frequency=repeat, enabled=True, position=9999,
                        details={"detail": repeat + " • Recurring", "taskId": task.id}))
                due = due_date(task)
                if due and due <= today:
                    step = 1 if repeat == "Daily" else 7
                    next_date = due + timedelta(days=step)
                    while next_date <= today:
                        next_date += timedelta(days=step)
                    exists = Task.query.filter_by(user_id=user_id, title=task.title,
                                                  due_date=next_date.isoformat()).first()
                    if not exists:
                        new_id = time_ns() // 1000
                        details = dict(task.details, id=new_id, date=next_date.isoformat(),
                                       dateKey="week", status="Pending")
                        row = Task(id=new_id, user_id=user_id, title=task.title,
                            category=task.category, status="Pending", priority=task.priority,
                            due_date=next_date.isoformat(), due_time=task.due_time,
                            duration=task.duration, scheduling=task.scheduling,
                            details=details, position=task.position + 1)
                        db.session.add(row)
        group = EXTENDED_RULES[rule_id][2] if rule_id in EXTENDED_RULES else CORE_GROUPS[rule_id]
        result = {"id": rule_id, "group": group, "condition": condition, "action": action,
                  "status": status, "trigger": str(evidence) if triggered else "No matching records", "reason": condition,
                  "decision": (("Recommendation: " + action) if rule_id in EXTENDED_RULES else action)
                              if status == "Activated" else "No action taken",
                  "result": status, "timestamp": datetime.now(timezone.utc).isoformat()}
        if not preview:
            db.session.add(RuleExecutionHistory(user_id=user_id, rule_id=rule_id, result=result))
        results.append(result)
    if not preview:
        db.session.commit()
    return results
