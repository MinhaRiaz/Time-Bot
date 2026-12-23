from datetime import date, timedelta

from .extensions import db
from .models import Activity, ActivityCompletion

DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def activity_done(activity, day):
    row = db.session.get(ActivityCompletion, (activity.id, day.isoformat()))
    return bool(row and row.done)


def set_activity_done(activity, day, done):
    key = (activity.id, day.isoformat())
    row = db.session.get(ActivityCompletion, key)
    if row is None:
        row = ActivityCompletion(activity_id=key[0], date=key[1])
        db.session.add(row)
    row.done = done


def migrate_legacy_completions():
    """Keep old weekly checkmarks in the week they were last represented."""
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    for activity in Activity.query.filter_by(done=True).all():
        if activity.day in DAYS:
            day = monday + timedelta(days=DAYS.index(activity.day))
            if not db.session.get(ActivityCompletion, (activity.id, day.isoformat())):
                set_activity_done(activity, day, True)
        activity.done = False
    db.session.commit()
