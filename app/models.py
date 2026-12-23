from datetime import datetime, timezone
from time import time_ns

from .extensions import db


def utcnow():
    return datetime.now(timezone.utc)


def new_record_id():
    # Task and reminder IDs also appear in browser data as microsecond timestamps.
    return time_ns() // 1000


def timestamp_id_type():
    return db.BigInteger().with_variant(db.Integer(), "sqlite")


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, default="Time Bot user")
    role = db.Column(db.String(160), nullable=False, default="University Student • Computer Science")


class LocalAccount(db.Model):
    """The single account that owns this installation's existing local data."""
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(254), nullable=False, unique=True)
    password_hash = db.Column(db.Text, nullable=False)


class UserPreference(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.ForeignKey("user.id"), nullable=False, index=True)
    key = db.Column(db.String(80), nullable=False)
    value = db.Column(db.JSON, nullable=False)
    __table_args__ = (db.UniqueConstraint("user_id", "key"),)


class Task(db.Model):
    id = db.Column(timestamp_id_type(), primary_key=True, default=new_record_id)
    user_id = db.Column(db.ForeignKey("user.id"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(40), nullable=False)
    status = db.Column(db.String(40), nullable=False)
    priority = db.Column(db.String(20), nullable=False)
    due_date = db.Column(db.String(40))
    due_time = db.Column(db.String(40))
    duration = db.Column(db.String(40))
    scheduling = db.Column(db.String(20))
    details = db.Column(db.JSON, nullable=False, default=dict)
    position = db.Column(db.Integer, default=0)


class TaskCompletionHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.ForeignKey("task.id", ondelete="SET NULL"))
    user_id = db.Column(db.ForeignKey("user.id"), nullable=False)
    status = db.Column(db.String(40), nullable=False)
    timestamp = db.Column(db.DateTime(timezone=True), default=utcnow)


class Schedule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.ForeignKey("user.id"), nullable=False, unique=True)


class Activity(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    schedule_id = db.Column(db.ForeignKey("schedule.id"), nullable=False, index=True)
    day = db.Column(db.String(3), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    time = db.Column(db.String(40))
    category = db.Column(db.String(40))
    done = db.Column(db.Boolean, default=False)
    position = db.Column(db.Integer, default=0)


class ActivityCompletion(db.Model):
    activity_id = db.Column(db.ForeignKey("activity.id", ondelete="CASCADE"), primary_key=True)
    date = db.Column(db.String(10), primary_key=True)
    done = db.Column(db.Boolean, nullable=False, default=False)


class RecurringActivity(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.ForeignKey("user.id"), nullable=False)
    activity_id = db.Column(db.ForeignKey("activity.id"))
    frequency = db.Column(db.String(20), nullable=False)


class Reminder(db.Model):
    id = db.Column(timestamp_id_type(), primary_key=True, default=new_record_id)
    user_id = db.Column(db.ForeignKey("user.id"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    time = db.Column(db.String(40))
    frequency = db.Column(db.String(20), nullable=False)
    enabled = db.Column(db.Boolean, default=True)
    details = db.Column(db.JSON, nullable=False, default=dict)
    position = db.Column(db.Integer, default=0)


class WellnessEntry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.ForeignKey("user.id"), nullable=False)
    kind = db.Column(db.String(30), nullable=False)
    value = db.Column(db.JSON, nullable=False)
    timestamp = db.Column(db.DateTime(timezone=True), default=utcnow)


class RuleDefinition(db.Model):
    id = db.Column(db.String(20), primary_key=True)
    description = db.Column(db.Text, nullable=False)
    enabled = db.Column(db.Boolean, default=True)


class RuleExecutionHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.ForeignKey("user.id"), nullable=False)
    rule_id = db.Column(db.ForeignKey("rule_definition.id"))
    result = db.Column(db.JSON, nullable=False)
    timestamp = db.Column(db.DateTime(timezone=True), default=utcnow)


class ScheduleProposal(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.ForeignKey("user.id"), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Pending")
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)


class ScheduleChange(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    proposal_id = db.Column(db.ForeignKey("schedule_proposal.id"), nullable=False)
    change = db.Column(db.JSON, nullable=False)
