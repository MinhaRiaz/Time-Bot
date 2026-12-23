"""Find dated study blocks while protecting the weekly routine."""
from datetime import date, datetime, timedelta

from .expert import knowledge, evaluate, due_date
from .extensions import db
from .models import ScheduleProposal, ScheduleChange, Task, UserPreference
from .storage import DAYS
from .rules_extended import EXTENDED_RULES


def minutes(text, default=None):
    for fmt in ("%I:%M %p", "%H:%M", "%I %p"):
        try:
            t = datetime.strptime((text or "").strip().upper(), fmt)
            return t.hour * 60 + t.minute
        except ValueError:
            pass
    return default


def clock(value):
    return f"{value // 60 % 12 or 12}:{value % 60:02d} {'AM' if value < 720 else 'PM'}"


def propose(user_id, request, now=None):
    now = now or datetime.now()
    duration = int(request["duration"])
    deadline = date.fromisoformat(request["deadline"])
    kind = request.get("kind", "study")
    if kind not in ("study", "wellness", "personal"):
        raise ValueError("Choose a valid plan type.")
    if not 15 <= duration <= 1440 or deadline < now.date() or deadline > now.date() + timedelta(days=30):
        raise ValueError("Use 15–1440 minutes and a deadline within 30 days.")
    tasks, activities = knowledge(user_id)
    routine = UserPreference.query.filter_by(user_id=user_id, key="routine").first()
    fields = routine.value if routine and isinstance(routine.value, list) else []
    wake = minutes(fields[3] if len(fields) > 3 else "", 420)
    sleep = minutes(fields[4] if len(fields) > 4 else "", 1350)
    if sleep <= wake:
        sleep = 1440
    # Weekly activities are commitments. Their default duration is one hour.
    protected = []
    day = now.date()
    while day <= deadline:
        start = now.hour * 60 + now.minute if day == now.date() else 0
        start = max(start, wake)
        blocks = []
        # Protect meal preferences even when the weekly planner is empty.
        import re
        meals = fields[6] if len(fields) > 6 else "8:00 AM, 1:30 PM, 8:00 PM"
        for time in re.findall(r"\d{1,2}:\d{2}\s*[AP]M", str(meals), re.I):
            at = minutes(time)
            if at is not None:
                blocks.append((at, min(1440, at + 30), "Meal"))
        for task in tasks:
            if task.status == "Completed" or due_date(task) != day:
                continue
            if kind == "study" and task.scheduling != "Fixed" and not str((task.details or {}).get("desc", "")).startswith("Approved "):
                continue
            at = minutes(task.due_time)
            length = (task.duration or "").split()
            length = int(length[0]) if length and length[0].isdigit() else 60
            if at is not None:
                blocks.append((at, min(1440, at + length), task.title))
        for a in activities:
            if a.day != DAYS[day.weekday()]:
                continue
            at = minutes(a.time)
            if at is not None:
                length = 90 if a.category == "Study" else 60
                blocks.append((at, min(1440, at + length), a.title))
        protected.append((day, start, sleep, sorted(blocks)))
        day += timedelta(days=1)
    slots = []
    remaining = duration
    for day, start, end, blocks in protected:
        cursor = start
        for left, right, label in blocks + [(end, end, "Sleep")]:
            if left > cursor:
                available = min(left, end) - cursor
                while available >= 15 and remaining > 0:
                    length = min(90 if kind == "study" else 60, remaining, available)
                    slots.append({"date": day.isoformat(), "start": cursor,
                                  "minutes": length, "title": request["subject"]})
                    remaining -= length
                    cursor += length
                    available -= length
                    if remaining:
                        cursor += 15
                        available -= 15
            cursor = max(cursor, right)
            if cursor >= end or remaining <= 0:
                break
        if remaining <= 0:
            break
    rules = evaluate(user_id, request, duration - remaining, preview=True) if kind == "study" else []
    # Keep proposal explanations relevant to the requested schedule.
    def relevant(rule):
        if rule["id"] not in EXTENDED_RULES:
            return True
        if rule["id"] == "R-25":
            return True
        if rule["id"] == "R-13":
            return any(slot["date"] in rule["trigger"] for slot in slots)
        if rule["id"] in ("R-20", "R-21", "R-27"):
            return any(slot["date"] == now.date().isoformat() for slot in slots)
        return False
    plan = {"request": request, "slots": slots, "unallocated": remaining,
            "rules": [r for r in rules if r["status"] == "Activated" and relevant(r)],
            "priority_changes": [{"id": t.id, "title": t.title, "priority": "High"}
                                 for r in rules if r["status"] == "Activated"
                                 for t in tasks if t.status != "Completed"
                                 and t.priority != "High"
                                 and ((t.title in r["trigger"] and r["id"] == "R-01")
                                      or (t.title in r["trigger"] and r["id"] == "R-02"))],
            "flexible_alternatives": [t.title for t in tasks if t.scheduling == "Flexible"
                                      and t.status != "Completed"] if remaining else [],
            "protected": [{"date": d.isoformat(), "start": l, "end": r, "title": name}
                          for d, _, _, blocks in protected for l, r, name in blocks]}
    proposal = ScheduleProposal(user_id=user_id, status="Pending")
    db.session.add(proposal)
    db.session.flush()
    db.session.add(ScheduleChange(proposal_id=proposal.id, change=plan))
    db.session.commit()
    return dict(plan, id=proposal.id, status=proposal.status)


def decide(user_id, proposal_id, decision):
    proposal = ScheduleProposal.query.filter_by(id=proposal_id, user_id=user_id).first()
    if not proposal:
        raise LookupError("Proposal not found.")
    if proposal.status != "Pending" or decision not in ("accept", "reject"):
        raise ValueError("This proposal cannot be changed.")
    change = ScheduleChange.query.filter_by(proposal_id=proposal.id).first().change
    if decision == "accept":
        # Store dated tasks only after explicit approval.
        from time import time_ns
        for change_item in change.get("priority_changes", []):
            task = Task.query.filter_by(id=change_item["id"], user_id=user_id).first()
            if task:
                task.priority = change_item["priority"]
                task.details = dict(task.details, priority=task.priority)
        position = Task.query.filter_by(user_id=user_id).count()
        for index, slot in enumerate(change["slots"]):
            if index == 0 and change["request"].get("reschedule_task_id"):
                task = Task.query.filter_by(id=change["request"]["reschedule_task_id"], user_id=user_id).first()
                if not task or task.scheduling == "Fixed":
                    raise ValueError("The original task cannot be rescheduled.")
                task.due_date = slot["date"]
                task.due_time = clock(slot["start"])
                task.duration = f'{slot["minutes"]} min'
                task.status = "Rescheduled"
                task.details = dict(task.details, date=task.due_date, time=task.due_time,
                                    dur=task.duration, status=task.status, dateKey="week")
                continue
            task_id = time_ns() // 1000 + index
            kind = change["request"].get("kind", "study")
            category = {"study": "Study", "wellness": "Health", "personal": "Personal"}[kind]
            item = {"id": task_id, "title": slot["title"], "desc": "Approved " + kind + " block",
                    "cat": category, "status": "Pending", "priority": "High" if kind == "study" else "Medium",
                    "date": slot["date"], "dateKey": "today" if slot["date"] == date.today().isoformat() else "week",
                    "time": clock(slot["start"]), "dur": f'{slot["minutes"]} min',
                    "flex": "Flexible", "repeat": "Once", "remActive": False, "rem": ""}
            db.session.add(Task(id=task_id, user_id=user_id, title=item["title"], category=category,
                                status="Pending", priority=item["priority"], due_date=item["date"],
                                due_time=item["time"], duration=item["dur"], scheduling="Flexible",
                                details=item, position=position + index))
    proposal.status = "Accepted" if decision == "accept" else "Rejected"
    db.session.commit()
    return {"id": proposal.id, "status": proposal.status}
