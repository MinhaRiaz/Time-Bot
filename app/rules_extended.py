"""Additional advisory rules. Evidence is computed from saved local records."""
from collections import Counter
from datetime import datetime, timedelta
import re

EXTENDED_RULES = {
    "R-09": ("An overdue task has high priority", "Review the overdue high-priority task first", "Deadlines"),
    "R-10": ("A task is due today", "Reserve time for today's deadline", "Deadlines"),
    "R-11": ("Two or more tasks are due today", "Order today's deadlines by priority and effort", "Deadlines"),
    "R-12": ("Two or more tasks are due tomorrow", "Prepare for tomorrow's deadlines in advance", "Deadlines"),
    "R-13": ("Fixed commitments overlap in the next seven days", "Review the conflicting commitments", "Schedule"),
    "R-14": ("An open task has no valid due date", "Add a due date if the task has a deadline", "Task details"),
    "R-15": ("An open task has no valid duration", "Estimate the time needed for the task", "Task details"),
    "R-16": ("A fixed task has no valid start time", "Set the fixed task's start time", "Task details"),
    "R-17": ("An open task lasts more than 90 minutes", "Split the task into shorter sessions", "Workload"),
    "R-18": ("At least three open tasks take 15 minutes or less", "Consider batching the short tasks", "Workload"),
    "R-19": ("A low-priority task is due within two days", "Review its priority before the deadline", "Deadlines"),
    "R-20": ("Today's tasks total at least four hours", "Review today's workload and move flexible work if needed", "Workload"),
    "R-21": ("Today's study tasks total at least three hours", "Spread study time across manageable blocks", "Workload"),
    "R-22": ("Today's study sessions have less than 15 minutes between them", "Add a break between the sessions", "Wellness"),
    "R-23": ("A task overlaps a saved meal time today", "Move flexible work away from the meal", "Wellness"),
    "R-24": ("A task overlaps the saved sleep window today", "Move flexible work outside the sleep window", "Wellness"),
    "R-25": ("The saved routine allows less than seven hours of sleep", "Review the sleep and wake times", "Wellness"),
    "R-26": ("The weekly schedule has no exercise activity", "Consider adding a suitable movement break", "Wellness"),
    "R-27": ("Fixed commitments run for three hours without a 15-minute gap today", "Look for a break around the commitments", "Schedule"),
    "R-28": ("A high-priority task due tomorrow has no enabled reminder", "Consider setting a reminder for the task", "Deadlines"),
    "R-29": ("Open tasks share the same title", "Check whether the duplicate titles refer to separate tasks", "Task details"),
    "R-30": ("An overdue task is flexible", "Review a new time for the overdue task", "Schedule"),
}


def time_minutes(value):
    for fmt in ("%I:%M %p", "%H:%M", "%I %p"):
        try:
            t = datetime.strptime(str(value or "").strip().upper(), fmt)
            return t.hour * 60 + t.minute
        except ValueError:
            pass
    return None


def duration_minutes(value):
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(min(?:ute)?s?|hrs?|hours?)\s*", str(value or ""), re.I)
    if not match:
        return None
    result = int(float(match[1]) * (60 if match[2].lower().startswith("h") else 1))
    return result if result > 0 else None


def extended_conditions(tasks, activities, fields, reminders, today, due_date):
    active = [t for t in tasks if t.status != "Completed"]
    dated = [(t, due_date(t)) for t in active]
    today_tasks = [t for t, day in dated if day == today]
    tomorrow_tasks = [t for t, day in dated if day == today + timedelta(days=1)]
    overdue = [t for t, day in dated if t.status == "Overdue" or (day and day < today)]
    lengths = {t.id: duration_minutes(t.duration) for t in active}
    names = lambda rows: [t.title for t in rows]
    fixed = []
    days = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
    for t, day in dated:
        start = time_minutes(t.due_time)
        if day and today <= day < today + timedelta(days=7) and t.scheduling == "Fixed" and start is not None:
            fixed.append((day, start, start + (lengths[t.id] or 60), t.title))
    for offset in range(7):
        day = today + timedelta(days=offset)
        for a in activities:
            start = time_minutes(a.time)
            if a.day == days[day.weekday()] and a.category in ("University", "Meals", "Sleep") and start is not None:
                fixed.append((day, start, start + 60, a.title))
    conflicts = []
    fixed.sort(key=lambda x: (x[0], x[1]))
    for index, (day, start, end, title) in enumerate(fixed):
        for next_index in range(index + 1, len(fixed)):
            other_day, left, right, other = fixed[next_index]
            if other_day != day or left >= end:
                break
            if start < right:
                conflicts.append(f"{day}: {title} / {other}")
                if len(conflicts) >= 20:
                    break
        if len(conflicts) >= 20:
            break
    timed = [(t, time_minutes(t.due_time), lengths[t.id]) for t in today_tasks]
    study = sorted((start, start + length, t.title) for t, start, length in timed
                   if t.category == "Study" and start is not None and length)
    short_gaps = [f"{a[2]} / {b[2]}" for a, b in zip(study, study[1:]) if 0 <= b[0] - a[1] < 15]
    meal_text = fields[6] if len(fields) > 6 else ""
    meals = [time_minutes(s) for s in re.findall(r"\d{1,2}:\d{2}\s*[AP]M", str(meal_text), re.I)]
    meal_overlap = [t.title for t, start, length in timed if start is not None and length
                    and any(m is not None and start < m + 30 and m < start + length for m in meals)]
    wake = time_minutes(fields[3]) if len(fields) > 3 else None
    sleep = time_minutes(fields[4]) if len(fields) > 4 else None
    sleep_overlap = []
    if wake is not None and sleep is not None and sleep != wake:
        windows = [(sleep, 1440), (0, wake)] if sleep > wake else [(sleep, wake)]
        sleep_overlap = [t.title for t, start, length in timed if start is not None and length
                         and any(start < end and left < start + length for left, end in windows)]
    runs = []
    for _, start, end, title in sorted((x for x in fixed if x[0] == today), key=lambda x: x[1]):
        if runs and start - runs[-1][1] < 15:
            runs[-1][1] = max(runs[-1][1], end)
            runs[-1][2].append(title)
        else:
            runs.append([start, end, [title]])
    long_runs = [", ".join(titles) for start, end, titles in runs if end - start >= 180]
    enabled_reminders = [r for r in reminders if r.enabled]
    def has_reminder(t):
        return bool((t.details or {}).get("remActive")) or any(
            (r.details or {}).get("taskId") == t.id or r.title.lower() == (t.title + " reminder").lower()
            for r in enabled_reminders)
    no_reminder = [t for t in tomorrow_tasks if t.priority == "High" and not has_reminder(t)]
    counts = Counter(t.title.strip().casefold() for t in active)
    duplicates = sorted({t.title for t in active if counts[t.title.strip().casefold()] > 1})
    total = sum(lengths[t.id] or 0 for t in today_tasks)
    study_total = sum(lengths[t.id] or 0 for t in today_tasks if t.category == "Study")
    def result(rows):
        return bool(rows), names(rows)
    return {
        "R-09": result([t for t in overdue if t.priority == "High"]),
        "R-10": result(today_tasks),
        "R-11": (len(today_tasks) >= 2, names(today_tasks)),
        "R-12": (len(tomorrow_tasks) >= 2, names(tomorrow_tasks)),
        "R-13": (bool(conflicts), conflicts),
        "R-14": result([t for t, day in dated if not day]),
        "R-15": result([t for t in active if lengths[t.id] is None]),
        "R-16": result([t for t in active if t.scheduling == "Fixed" and time_minutes(t.due_time) is None]),
        "R-17": result([t for t in active if (lengths[t.id] or 0) > 90]),
        "R-18": (sum(0 < (lengths[t.id] or 0) <= 15 for t in active) >= 3,
                 names([t for t in active if 0 < (lengths[t.id] or 0) <= 15])),
        "R-19": result([t for t, day in dated if day and 0 <= (day - today).days <= 2 and t.priority == "Low"]),
        "R-20": (total >= 240, f"{total} known minutes today"),
        "R-21": (study_total >= 180, f"{study_total} study minutes today"),
        "R-22": (bool(short_gaps), short_gaps),
        "R-23": (bool(meal_overlap), meal_overlap),
        "R-24": (bool(sleep_overlap), sleep_overlap),
        "R-25": (wake is not None and sleep is not None and (wake - sleep) % 1440 < 420,
                 "Saved sleep and wake times"),
        "R-26": (bool(activities) and not any(a.category == "Exercise" for a in activities),
                 "Weekly activity categories"),
        "R-27": (bool(long_runs), long_runs),
        "R-28": result(no_reminder),
        "R-29": (bool(duplicates), duplicates),
        "R-30": result([t for t in overdue if t.scheduling == "Flexible"]),
    }
