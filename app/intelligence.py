from datetime import date, timedelta

from flask import Blueprint, request

from .ai import extract, advice, issue_type, issue_support
from .expert import evaluate
from .extensions import db
from .models import (RuleDefinition, RuleExecutionHistory, ScheduleProposal, ScheduleChange,
                     Activity, Schedule, Task, Reminder, TaskCompletionHistory)
from .scheduling import propose, decide, clock
from .storage import local_user, DAYS

intelligence = Blueprint("intelligence", __name__, url_prefix="/api")


@intelligence.get("/report")
def report():
    from .expert import due_date
    user = local_user()
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    tasks = Task.query.filter_by(user_id=user.id).all()
    days = []
    for offset in range(7):
        day = monday + timedelta(days=offset)
        rows = [t for t in tasks if due_date(t) == day]
        days.append({"date": day.isoformat(), "total": len(rows),
                     "completed": sum(t.status == "Completed" for t in rows)})
    completed = sum(d["completed"] for d in days)
    total = sum(d["total"] for d in days)
    study = sum(int((t.duration or "0").split()[0]) for t in tasks
                if t.category == "Study" and t.status == "Completed"
                and (t.duration or "").split() and (t.duration or "").split()[0].isdigit()
                and due_date(t) and monday <= due_date(t) <= today)
    schedule = Schedule.query.filter_by(user_id=user.id).first()
    activities = Activity.query.filter_by(schedule_id=schedule.id).all() if schedule else []
    from .activity_completion import activity_done
    completed_activities = [a for a in activities if a.day in DAYS and
        monday + timedelta(days=DAYS.index(a.day)) <= today and
        activity_done(a, monday + timedelta(days=DAYS.index(a.day)))]
    routine = {"completed": len(completed_activities), "total": len(activities),
               "exercise": sum(a.category == "Exercise" for a in completed_activities),
               "breaks": sum(a.category == "Breaks" for a in completed_activities)}
    db.session.commit()
    return {"days": days, "completed": completed, "total": total,
            "study_minutes": study, "routine": routine, "pending_assignments": sum(
                t.category == "Assignments" and t.status != "Completed" for t in tasks)}


def pending_reminders(user):
    from datetime import datetime
    from .reminder_delivery import due_token, task_due_token
    from .models import UserPreference
    now = datetime.now()
    pref = UserPreference.query.filter_by(user_id=user.id, key="reminderDelivery").first()
    delivered = dict(pref.value) if pref and isinstance(pref.value, dict) else {}
    result = []
    tasks = Task.query.filter_by(user_id=user.id).all()
    task_ids = {task.id for task in tasks}
    for reminder in Reminder.query.filter_by(user_id=user.id, enabled=True):
        if (reminder.details or {}).get("taskId") in task_ids:
            continue
        token = due_token(reminder, now)
        if token and token not in delivered:
            result.append({"id": reminder.id, "title": reminder.title, "token": token})
    for task in tasks:
        token = task_due_token(task, now)
        if token and token not in delivered:
            result.append({"id": task.id, "title": task.title, "token": token})
    return result, delivered


@intelligence.get("/reminders/due")
def due_reminders():
    # Older open tabs cannot acknowledge playback. Do not deliver to them.
    if request.args.get("delivery") != "ack":
        return {"reminders": []}
    user = local_user()
    result, _ = pending_reminders(user)
    db.session.commit()
    return {"reminders": result}


@intelligence.post("/reminders/ack")
def acknowledge_reminders():
    from .storage import set_pref
    data = request.get_json(silent=True) or {}
    tokens = data.get("tokens")
    if not isinstance(tokens, list) or any(not isinstance(t, str) for t in tokens):
        return {"error": "Expected reminder tokens."}, 400
    user = local_user()
    pending, delivered = pending_reminders(user)
    valid = {item["token"] for item in pending}
    for token in tokens:
        if token in valid:
            delivered[token] = True
    set_pref(user, "reminderDelivery", dict(list(delivered.items())[-1000:]))
    db.session.commit()
    return {"ok": True}


@intelligence.post("/expert/evaluate")
def evaluate_rules():
    user = local_user()
    return {"rules": evaluate(user.id)}


@intelligence.get("/expert")
def expert_history():
    user = local_user()
    db.session.commit()
    history = RuleExecutionHistory.query.filter_by(user_id=user.id).order_by(
        RuleExecutionHistory.id.desc()).limit(80).all()
    latest = {}
    for row in history:
        latest.setdefault(row.rule_id, row.result)
    from .expert import knowledge
    current = evaluate(user.id, preview=True)
    for rule in current:
        previous = latest.get(rule["id"])
        rule["timestamp"] = previous.get("timestamp") if previous else None
    tasks, activities = knowledge(user.id)
    facts = {"tasks": len(tasks), "weekly_activities": len(activities),
             "fixed": [a.title for a in activities if a.category in ("University", "Meals", "Sleep")],
             "flexible": [t.title for t in tasks if t.scheduling == "Flexible"],
             "deadlines": [t.title + " · " + (t.due_date or "unscheduled") for t in tasks
                           if t.status != "Completed"]}
    return {"rules": current, "history": [r.result for r in history], "knowledge": facts}


@intelligence.put("/expert/rules/<rule_id>")
def toggle_rule(rule_id):
    user = local_user()
    from .expert import RULES
    if rule_id not in RULES:
        return {"error": "Unknown rule."}, 400
    rule = db.session.get(RuleDefinition, rule_id)
    if rule is None:
        rule = RuleDefinition(id=rule_id, description=RULES[rule_id][0], enabled=True)
        db.session.add(rule)
    data = request.get_json(silent=True) or {}
    if not rule or type(data.get("enabled")) is not bool:
        return {"error": "Unknown rule or invalid enabled value."}, 400
    rule.enabled = data["enabled"]
    db.session.commit()
    return {"ok": True}


@intelligence.post("/chat")
def chat():
    data = request.get_json(silent=True) or {}
    message = str(data.get("message", "")).strip()
    if not message or len(message) > 2000:
        return {"error": "Enter a message of at most 2000 characters."}, 400
    user = local_user()
    from .conversation import (clean_history, concept_answer, local_guidance,
                               provider_reply, supervised_coaching)
    history = clean_history(data.get("history"))
    kind = issue_type(message)
    if kind == "urgent":
        result = issue_support(message, kind)
        db.session.commit()
        return result
    coaching = supervised_coaching(message, history)
    if coaching:
        return coaching
    concept = concept_answer(message)
    if concept:
        db.session.commit()
        return concept
    info = extract(message)
    guidance = local_guidance(message, history)
    if guidance and info["intent"] not in ("day", "tasks", "reminders", "reschedule", "tomorrow"):
        # Preserve explicit study plans that already include scheduling details.
        if not (info["intent"] == "plan" and (info.get("duration") or info.get("deadline"))):
            if guidance.get("offer_schedule", {}).get("kind") in ("study", "personal"):
                reply = provider_reply(message, history)
                if reply:
                    guidance["reply"] = reply + (" Would you like to make time for this?" if "offer_schedule" in guidance else "")
            db.session.commit()
            return guidance
    if kind:
        result = issue_support(message, kind)
        db.session.commit()
        return result
    try:
        if info["intent"] == "scope":
            from .ai import general_support
            db.session.commit()
            result = general_support(message, use_provider=False)
            reply = provider_reply(message, history)
            if reply:
                result["reply"] = reply + (" Would you like to schedule time to work on it?"
                                           if "offer_schedule" in result else "")
            return result
        if info["intent"] == "advice":
            reply = advice(message)
            db.session.commit()
            return {"reply": reply + " Would you like to schedule time to try this?",
                    "offer_schedule": {"subject": "Practice time", "kind": "personal", "suggested_minutes": 20}}
        if info["intent"] in ("day", "tasks"):
            from .expert import due_date
            if info["intent"] == "day":
                from .today import build_today_items
                entries = [i for i in build_today_items(user, date.today()) if not i["done"]]
                db.session.commit()
                return {"reply": ("Today's pending schedule: " + "; ".join(
                    f"{i['time'] or 'No time'} {i['title']}" for i in entries)
                    + ". Review fixed commitments before choosing a study block.") if entries
                    else "No pending items are scheduled for today."}
            tasks = Task.query.filter_by(user_id=user.id).filter(Task.status != "Completed").all()
            if info["intent"] == "day" or "today" in message.lower():
                tasks = [t for t in tasks if due_date(t) == date.today()]
            elif "tomorrow" in message.lower():
                tasks = [t for t in tasks if due_date(t) == date.today() + timedelta(days=1)]
            tasks.sort(key=lambda t: (t.priority != "High", due_date(t) or date.max))
            if not tasks:
                return {"reply": "No open tasks match that period." if info["intent"] == "tasks"
                        else "No open tasks are due today."}
            titles = ", ".join(t.title for t in tasks[:5])
            return {"reply": ("Suggested priorities for today: " if info["intent"] == "day" else "Open tasks: ") + titles + "."}
        if info["intent"] == "reminders":
            db.session.commit()
            return {"reply": "Open Reminders to change a reminder's time or frequency.", "path": "/reminders"}
        if info["intent"] == "reschedule":
            candidates = Task.query.filter_by(user_id=user.id).filter(Task.status != "Completed").all()
            task = next((t for t in candidates if t.title.lower() in message.lower()), None)
            if task is None:
                db.session.commit()
                return {"reply": "Which task would you like to reschedule?",
                        "clarification": {"message": message, "field": "task"}}
            if task.scheduling == "Fixed":
                db.session.commit()
                return {"reply": "That task is marked fixed. Change its scheduling setting in Tasks if its time can move.",
                        "path": "/tasks"}
            duration = (task.duration or "").split()
            plan = propose(user.id, {"subject": task.title,
                "duration": int(duration[0]) if duration and duration[0].isdigit() else 60,
                "deadline": (date.today() + timedelta(days=1)).isoformat(),
                "reschedule_task_id": task.id})
            return {"reply": "Review the suggested new time before applying it.", "proposal": plan}
        if info["intent"] == "plan":
            prompts = {
                "subject": "What subject or task should I plan for?",
                "duration": "How much time do you need, in minutes or hours?",
                "deadline": "When should the plan be completed? You can say today, tomorrow, or a date."
            }
            for field, question in prompts.items():
                if not info.get(field):
                    return {"reply": question, "clarification": {"message": message, "field": field}}
            info["subject"] = str(info.get("subject") or "Study session")[:200]
            info["duration"] = int(info["duration"])
            plan = propose(user.id, info)
            return {"reply": "Your schedule proposal is ready for review.", "proposal": plan}
        if info["intent"] == "tomorrow":
            from .today import build_today_items
            rows = build_today_items(user, date.today() + timedelta(days=1))
            db.session.commit()
            return {"reply": "; ".join(f"{a['time'] or ''} {a['title']}" for a in rows) or "No activities planned for tomorrow."}
        db.session.commit()
        return {"reply": "Use Tasks to add or edit an assignment. For a plan, tell me the subject, duration and deadline, for example ‘DBMS exam tomorrow, 3 hours’.", "path": "/tasks"}
    except (ValueError, KeyError, TypeError) as error:
        db.session.rollback()
        return {"error": str(error)}, 400


@intelligence.get("/proposals/<int:proposal_id>")
def get_proposal(proposal_id):
    user = local_user()
    proposal = ScheduleProposal.query.filter_by(id=proposal_id, user_id=user.id).first()
    if not proposal:
        return {"error": "Proposal not found."}, 404
    change = ScheduleChange.query.filter_by(proposal_id=proposal.id).first()
    return dict(change.change, id=proposal.id, status=proposal.status)


@intelligence.post("/proposals")
def create_proposal():
    data = request.get_json(silent=True) or {}
    try:
        data["subject"] = str(data.get("subject", "")).strip()[:200]
        if not data["subject"]:
            raise ValueError("A subject is required.")
        return propose(local_user().id, data), 201
    except (ValueError, TypeError, KeyError) as error:
        db.session.rollback()
        return {"error": str(error)}, 400


@intelligence.post("/proposals/<int:proposal_id>/<decision>")
def proposal_decision(proposal_id, decision):
    user = local_user()
    try:
        return decide(user.id, proposal_id, decision)
    except LookupError as error:
        return {"error": str(error)}, 404
    except ValueError as error:
        return {"error": str(error)}, 400
