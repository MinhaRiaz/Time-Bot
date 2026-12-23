"""Focused conversation routing and optional AI suggestions."""
from datetime import date, timedelta
import re

import requests
from flask import current_app


def duration_in(text):
    match = re.search(r"(\d+(?:\.\d+)?|one|two|three|four|five|six)\s*(hours?|hrs?|minutes?|mins?)\b", text, re.I)
    if not match:
        return None
    words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
    amount = words.get(match[1].lower())
    if amount is None:
        amount = float(match[1])
    return int(amount * (60 if match[2].lower().startswith("h") else 1))


def deadline_in(text):
    lower = text.lower()
    iso = re.search(r"\b\d{4}-\d{2}-\d{2}\b", text)
    if iso:
        try:
            return date.fromisoformat(iso[0]).isoformat()
        except ValueError:
            return None
    if "tomorrow" in lower:
        return (date.today() + timedelta(days=1)).isoformat()
    if re.search(r"\btoday\b|\btonight\b", lower):
        return date.today().isoformat()
    return None


def issue_type(message):
    """Recognize support needs before interpreting words like 'schedule' as planning."""
    patterns = (
        ("urgent", r"chest pain|can(?:not|'t) breathe|difficulty breathing|suicid\w*|kill myself|hurt myself|want to die|overdose|severe bleeding"),
        ("health", r"headache|migraine|fever|sick|illness|pain|stomach ache|dizz\w*|nausea|injur\w*|doctor|medical|health|anxi\w*|stress\w*|depress\w*|exhaust\w*|tired|insomnia|sleep(?:ing)? (?:problem|issue|trouble)|can(?:not|'t) sleep"),
        ("personal", r"relationship|argument|friendship|lonely|grief|family problem|financial|money problem|debt|budget|work conflict|bully\w*|overwhelm\w*"),
    )
    return next((kind for kind, pattern in patterns if re.search(r"\b(?:" + pattern + r")\b", message, re.I)), None)


def issue_support(message, kind):
    """Return general support and an optional, non-clinical planning offer."""
    lower = message.lower()
    if kind == "urgent":
        if re.search(r"suicid|kill myself|hurt myself|want to die", lower):
            return {"reply": "I'm sorry you're dealing with this. If you may act on these feelings or are in immediate danger, call local emergency services now. Reach out to someone you trust or a local crisis line and stay with someone if possible. Are you safe right now?"}
        return {"reply": "These symptoms can require urgent help. Contact local emergency services now if symptoms are severe or happening right now. Ask someone nearby for help if possible. Are you able to get urgent help?"}
    key = current_app.config.get("AI_API_KEY")
    reply = None
    if key:
        try:
            response = requests.post(
                current_app.config["AI_API_URL"],
                headers={"Authorization": "Bearer " + key},
                json={"model": current_app.config["AI_MODEL"], "temperature": 0.3,
                      "messages": [
                          {"role": "system", "content": "Offer brief empathetic practical support for the user's specific issue. For health concerns provide general information only, avoid diagnosis and treatment prescriptions, suggest appropriate professional care. Flag urgent symptoms. Never claim to have changed a schedule. Do not ask about scheduling; the app handles that."},
                          {"role": "user", "content": message}]}, timeout=15)
            response.raise_for_status()
            candidate = response.json()["choices"][0]["message"]["content"].strip()
            if candidate and len(candidate) <= 2000:
                reply = candidate
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError, AttributeError):
            current_app.logger.warning("AI support unavailable; using local suggestions.")
    if kind == "health":
        if re.search(r"anxi|stress|depress", lower):
            fallback = "That sounds difficult. Consider a brief pause, a calming activity, or talking with someone you trust. If this persists or affects daily life, consider contacting a mental health professional."
            subject = "Quiet break"
        elif re.search(r"sleep|insomnia|tired|exhaust", lower):
            fallback = "Consider a quieter wind-down and a consistent sleep time. If tiredness or sleep problems persist, speak with a healthcare professional."
            subject = "Wind-down time"
        elif re.search(r"headache|migraine", lower):
            fallback = "A quiet break and some water may help if you can drink normally. Contact a healthcare professional if the headache is new, persistent or worsening. Seek urgent help for a sudden, severe headache."
            subject = "Quiet rest"
        elif re.search(r"fever|sick|illness|nausea", lower):
            fallback = "Rest and take fluids if you can tolerate them. Contact a healthcare professional if symptoms persist or worsen, and seek urgent help for severe symptoms."
            subject = "Rest time"
        else:
            fallback = "I'm sorry you're feeling unwell. Consider resting and contacting a healthcare professional for advice, especially if symptoms persist or worsen. Seek urgent help for severe symptoms."
            subject = "Rest or care time"
        category = "wellness"
    else:
        if re.search(r"financial|money|debt|budget", lower):
            fallback = "Start by listing essential expenses and upcoming payments. If a payment may be difficult, contact the provider early to ask about options. A qualified financial adviser can help with your situation."
        elif re.search(r"relationship|argument|friendship|family", lower):
            fallback = "Consider taking a pause before responding. When you feel ready, describe what happened and how it affected you, and listen to the other person's perspective."
        else:
            fallback = "That sounds challenging. Try identifying one part you can act on, write down a small next step, and consider talking it through with someone you trust."
        subject, category = "Time to work on next steps", "personal"
    return {"reply": (reply or fallback) + " Would you like to make time for a supportive activity in your schedule?",
            "offer_schedule": {"subject": subject, "kind": category, "suggested_minutes": 20}}


def general_support(message, use_provider=True):
    """Handle open-ended questions and offer planning for described problems."""
    if re.fullmatch(r"(hi|hello|hey|thanks|thank you)[! .]*", message, re.I):
        return {"reply": "I'm here to help. What would you like to work on?"}
    lower = message.lower()
    if re.search(r"computer|laptop|internet|wifi|software|app (?:is|won't)|not working|doesn't work", lower):
        reply = "Try narrowing down the problem. Note any error message, check the basic connections or settings, and try again. What happens when you try?"
    else:
        reply = "I can help you work through this. What have you tried so far, and what outcome are you hoping for?"
    key = current_app.config.get("AI_API_KEY") if use_provider else None
    if key:
        try:
            response = requests.post(
                current_app.config["AI_API_URL"],
                headers={"Authorization": "Bearer " + key},
                json={"model": current_app.config["AI_MODEL"], "temperature": 0.3,
                      "messages": [
                          {"role": "system", "content": "Answer the user's question with practical, concise help. Ask a clarifying question when needed. Avoid claiming actions were taken. For high-stakes matters give general information and suggest qualified help."},
                          {"role": "user", "content": message}]}, timeout=15)
            response.raise_for_status()
            candidate = response.json()["choices"][0]["message"]["content"].strip()
            if candidate and len(candidate) <= 2000:
                reply = candidate
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError, AttributeError):
            current_app.logger.warning("AI support unavailable; using local suggestions.")
    result = {"reply": reply}
    if re.search(r"\b(problem|issue|help|struggl\w*|broken|fix|not working|can.t|won.t|doesn.t|need to)\b", lower):
        result["reply"] += " Would you like to schedule time to work on it?"
        result["offer_schedule"] = {"subject": "Work on next steps", "kind": "personal", "suggested_minutes": 20}
    return result


def extract(message):
    """Recognize requests conservatively before proposing any schedule."""
    lower = message.lower().strip()
    if re.search(r"\b(reschedule|missed task)\b", lower):
        return {"intent": "reschedule"}
    if re.search(r"\breminders?\b", lower):
        return {"intent": "reminders"}
    if re.search(r"\b(schedule|activities)\b", lower) and "tomorrow" in lower and not duration_in(lower):
        return {"intent": "tomorrow"}
    if re.search(r"\bplan my day\b|\bplan today\b", lower):
        return {"intent": "day"}
    if re.search(r"\b(show|list|what|which)\b.*\b(tasks|assignments)\b", lower):
        return {"intent": "tasks"}
    if (re.match(r"\s*(how|why|what|tips|can you (?:help|suggest))\b", lower)
            and re.search(r"\b(focus|study|studying|procrastinat\w*|time management|sleep|breaks?|routine)\b", lower)
            and not re.search(r"\b(schedule|plan)\b", lower)):
        return {"intent": "advice"}
    duration = duration_in(message)
    deadline = deadline_in(message)
    planning = bool(re.search(r"\b(plan|schedule|study|studying|exam|assignment|test|preparation|prepare)\b", lower))
    if planning:
        subject = re.search(r"\bsubject:\s*([^,;]+)", message, re.I)
        if subject:
            subject = subject[1].strip()
        else:
            match = re.search(r"\b([\w+#]+)\s+(exam|assignment|test)\b", message, re.I)
            if match and match[1].lower() not in {"an", "a", "my", "the", "some"}:
                subject = match[1] + " preparation"
            else:
                match = re.search(r"\b(?:study|studying|prepare for|schedule|plan)\s+(?:for\s+)?([\w+#]+(?:\s+[\w+#]+)?)", message, re.I)
                subject = match[1].strip() if match and match[1].lower() not in {
                    "my day", "study time", "a plan", "a weekly", "for", "today", "tomorrow", "time", "session"
                } else None
                if subject:
                    subject = re.split(r"\s+(?:for|today|tomorrow|tonight)\b", subject, flags=re.I)[0]
        return {"intent": "plan", "subject": subject, "duration": duration, "deadline": deadline}
    if re.search(r"\b(tasks?|assignments?)\b", lower):
        return {"intent": "tasks"}
    if re.search(r"\b(focus|procrastinat\w*|time management|study tips|sleep|breaks?|routine)\b", lower):
        return {"intent": "advice"}
    return {"intent": "scope"}


def advice(message):
    """Use the configured provider for relevant advice, with local fallbacks."""
    key = current_app.config.get("AI_API_KEY")
    if key:
        try:
            response = requests.post(
                current_app.config["AI_API_URL"],
                headers={"Authorization": "Bearer " + key},
                json={"model": current_app.config["AI_MODEL"], "temperature": 0.3,
                      "messages": [
                          {"role": "system", "content": "You are Time Bot, a time management assistant. Answer only the user's specific question with concise, practical suggestions. Ask a follow-up only if essential to answer that question. Do not add unrelated advice, questions, or claim to change anything. If outside time management, explain your scope briefly."},
                          {"role": "user", "content": message}]}, timeout=15)
            response.raise_for_status()
            reply = response.json()["choices"][0]["message"]["content"].strip()
            if reply and len(reply) <= 2000:
                return reply
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError, AttributeError):
            current_app.logger.warning("AI advice unavailable; using local suggestions.")
    lower = message.lower()
    if re.search(r"focus|procrastinat|distract", lower):
        return "Try starting with one small task for 25 minutes. Silence distractions during that block and take a short break afterward."
    if "sleep" in lower:
        return "Keep a consistent bedtime and leave a quiet wind-down period before sleep. Protect that time when planning work."
    if re.search(r"study|studying", lower):
        return "Try recalling the material without looking at your notes, then check your answers. Revisit the parts you missed in a later study block."
    if re.search(r"break|rest", lower):
        return "Try a short break between focused work blocks. Adjust the length to how tired you feel."
    if "routine" in lower:
        return "Start with your fixed commitments and preferred wake and sleep times. Add one manageable activity at a time."
    return "List your priorities, estimate how long each needs, and leave a little spare time between commitments."
