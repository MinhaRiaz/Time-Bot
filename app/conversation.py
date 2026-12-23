"""Local conversational guidance and bounded follow-up context."""
import re
from datetime import date, timedelta

import requests
from flask import current_app


ROUTINE_QUESTIONS = {
    "en": (
        "First, what time do you usually wake up and go to sleep, and what fixed commitments (classes, work, commute) should I protect?",
        "What are you studying, when is the next deadline, and how much study time can you realistically give it each day?",
        "When do you prefer to exercise, how long feels manageable, and what break pattern or phone habit should I account for?",
    ),
    "ur": (
        "Sab se pehle, aap aam tor par kis waqt uthte aur sote hain? Classes, kaam ya commute ke fixed times bhi bata dein taa-ke main unhein schedule mein protect karun.",
        "Aap kis subject ya goal ke liye study kar rahe hain, deadline kab hai, aur roz realistically kitna waqt nikal sakte hain?",
        "Exercise ya walk kis waqt aur kitni der karna pasand karenge? Breaks kaise chahiye aur phone sab se zyada kab distract karta hai?",
    ),
}


def _roman_urdu(text):
    return bool(re.search(
        r"\b(?:mujhe|mujhy|smjh|samajh|nahi|nahin|kaisy|kaise|karun|kro|hai|hoon|parhai|waqt)\b",
        text, re.I))


def _routine_request(message):
    message = normalize(message)
    domains = (
        r"\b(?:study|studying|exam|homework|parhai)\b",
        r"\b(?:breaks?|rest|relax\w*)\b",
        r"\b(?:health|wellness|sehat|sleep|meals?)\b",
        r"\b(?:exercise|workout|gym|walk|fitness)\b",
        r"\b(?:phone|mobile|screen time|social media|scroll\w*)\b",
    )
    count = sum(bool(re.search(pattern, message, re.I)) for pattern in domains)
    planning = re.search(
        r"\b(?:manage\w*|routine|schedule|balance|organis\w*|organiz\w*|"
        r"overwhelm\w*|confus\w*|don.t understand|not sure)\b", message, re.I)
    return count >= 3 or (count >= 2 and planning is not None)


def supervised_coaching(message, history):
    """Ask a few focused questions before proposing a user-shaped study plan."""
    previous_assistant = next(
        (item["content"] for item in reversed(history) if item["role"] == "assistant"), "")
    questions = ROUTINE_QUESTIONS
    stage = next(
        (index for language_questions in questions.values()
         for index, question in enumerate(language_questions)
         if previous_assistant.rstrip().endswith(question)),
        None)

    if stage is None and not _routine_request(message):
        return None

    roman_urdu = _roman_urdu(" ".join(
        [item["content"] for item in history if item["role"] == "user"] + [message]))
    language = "ur" if roman_urdu else "en"
    questions_for_language = questions[language]

    if stage is None:
        intro = ("Theek hai - main andaza lagane ke bajaye kuch zaroori sawal poochunga."
                 if roman_urdu else
                 "I'll ask a few focused questions rather than guess at your routine.")
        return {"reply": intro + "\n\n" + questions_for_language[0]}
    if stage < 2:
        acknowledgement = ("Shukriya. " if roman_urdu else "Thanks. ")
        return {"reply": acknowledgement + questions_for_language[stage + 1]}

    answers = [item["content"] for item in history
               if item["role"] == "user" and item["content"]][-2:] + [message]
    study_answer = answers[1] if len(answers) > 1 else ""
    routine_answer = answers[2] if len(answers) > 2 else message

    from .ai import deadline_in, duration_in
    duration = duration_in(study_answer) or 120
    duration = max(15, min(duration, 1440))
    subject_match = re.search(
        r"\b([A-Za-z][A-Za-z0-9+#-]*(?:\s+[A-Za-z][A-Za-z0-9+#-]*){0,2})"
        r"\s+(?:exam|test|assignment)\b", study_answer, re.I)
    subject = (subject_match[1].strip() + " preparation") if subject_match else "Study time"
    deadline = deadline_in(study_answer)
    if deadline:
        requested_day = date.fromisoformat(deadline)
        if date.today() <= requested_day <= date.today() + timedelta(days=30):
            deadline = requested_day.isoformat()
        else:
            deadline = None

    short_breaks = bool(re.search(r"\b(?:short|5|10)\s*(?:-| )?(?:minute|min)?\s*break", routine_answer, re.I))
    phone_distracts = bool(re.search(r"\b(?:phone|mobile|scroll|social media|notifications?)\b",
                                     routine_answer, re.I))
    if roman_urdu:
        break_tip = ("25-30 minute study blocks ke baad 5 minute ka break rakhein."
                     if short_breaks else
                     "45 minute study ke baad 10 minute ka break rakhein.")
        phone_tip = ("Study block ke dauran phone silent karke door rakhein; break mein check karein."
                     if phone_distracts else
                     "Phone check karne ke liye breaks mein chhota, muqarrar waqt rakhein.")
        reply = (
            f"Aapki di hui maloomat ke mutabiq: routine/commitments: {answers[0][:160]}; "
            f"study goal: {study_answer[:160]}; exercise aur phone: {routine_answer[:160]}. "
            f"Classes, neend aur khanay ke waqt protect rakhein; {break_tip} "
            f"Aapke bataye hue waqt par manageable walk/exercise rakhein, aur {phone_tip} "
            f"Main {subject} ke liye {duration} minute ka schedule preview bana raha hoon. "
            "Preview dekh kar approve karenge tabhi schedule mein save hoga."
        )
    else:
        break_tip = ("Try 25-30 minute study blocks followed by 5-minute breaks."
                     if short_breaks else
                     "Try 45-minute study blocks followed by 10-minute breaks.")
        phone_tip = ("Keep your phone on Do Not Disturb and out of reach during study; check it during breaks."
                     if phone_distracts else
                     "Choose a short, planned phone-check window during breaks.")
        reply = (
            f"I'll build around what you shared: routine/commitments: {answers[0][:160]}; "
            f"study goal: {study_answer[:160]}; exercise and phone: {routine_answer[:160]}. "
            f"Keep classes, sleep and meals protected; {break_tip} "
            f"Place a manageable walk or exercise session at the time you named, and {phone_tip} "
            f"I can preview a {duration}-minute plan for {subject}. It is only saved after you approve it."
        )
    offer = {"subject": subject, "kind": "study", "suggested_minutes": duration}
    if deadline:
        offer["deadline"] = deadline
    return {"reply": reply, "offer_schedule": offer}


# Each entry includes a practical first response and a distinct follow-up.
TOPICS = (
    ("motivation", r"no motivation|unmotivated|lack (?:of )?motivation|don.t feel like (?:studying|working)|give up",
     "Choose one small goal for today and define what done looks like. Start with a manageable action, then check how you feel before continuing. A short break can help if you are worn out.",
     "Is the task unclear, too large, or are you feeling exhausted? The next step depends on what is getting in the way.", "Small goal", "personal"),
    ("procrastination", r"procrastinat\w*|can.t (?:start|begin)|put(?:ting)? (?:it|things|work) off|avoid(?:ing)? (?:work|study)",
     "Make the first step small enough to start. Open the material, choose one question, and work on it for five minutes. After that, decide whether to continue for another short block.",
     "Starting feels easier when the next action is clear and small. Pick a task and tell me which part is stopping you.", "Start one task", "personal"),
    ("focus", r"focus\w*|concentrat\w*|distract\w*|attention",
     "Choose one task and silence notifications for 25 minutes. Keep a note of distracting thoughts, then return to the task. Take a short break afterward.",
     "Try reducing one distraction first. Is it your phone, noise, or a task that feels unclear?", "Focus block", "study"),
    ("sleep", r"insomnia|can.t sleep|cannot sleep|sleep(?:ing)? (?:problem|issue|trouble)|tired|exhaust\w*|bedtime",
     "Try a consistent wake-up time and a quiet wind-down before bed. Leave demanding work for earlier if possible. If sleep problems or tiredness persist, speak with a healthcare professional.",
     "A steady routine can help your body anticipate rest. Is the difficulty falling asleep, staying asleep, or finding enough time for sleep?", "Wind-down time", "wellness"),
    ("stress", r"stress\w*|anxi\w*|overwhelm\w*|panic\w*|depress\w*|feel(?:ing)? (?:down|sad|low)",
     "That sounds difficult. Take a brief pause and choose one manageable next step. If it helps, talk with someone you trust. Consider professional support if these feelings persist or affect daily life.",
     "You can separate what needs attention today from what can wait. What is the main thing weighing on you right now?", "Quiet break", "wellness"),
    ("headache", r"headache|migraine",
     "A quiet break and water may help if you can drink normally. Contact a healthcare professional if the headache is new, persistent, or worsening. Seek urgent help for a sudden, severe headache.",
     "I cannot identify the cause here. Is this new or recurring, and has it become sudden or severe? A clinician can assess it.", "Quiet rest", "wellness"),
    ("study", r"exam\w*|revision|revise|study(?:ing)?|learn(?:ing)?|memor\w*|assignment\w*",
     "Start by listing the topics or requirements. Work on the most urgent or difficult one first, then test yourself without looking at your notes. Review the gaps in a later block.",
     "Try splitting the material into small topics and testing recall after each one. Which subject or deadline are you working with?", "Study preparation", "study"),
    ("time", r"time management|too much (?:work|to do)|busy|prioriti\w*|manage (?:my )?time|workload|deadline\w*",
     "List your commitments and deadlines. Pick the most important next action, estimate its length, and put it in an open slot with a break. Move lower-priority work if the day is full.",
     "A useful priority combines urgency and impact. What is due first, and which task would have the biggest consequence if delayed?", "Priority work", "personal"),
    ("money", r"budget\w*|debt|financial|money problem|bills|expenses",
     "List essential expenses and upcoming payments first. Compare them with your available income. If a payment may be difficult, contact the provider early about options. A qualified adviser can help with your situation.",
     "Start with amounts and due dates, then identify any shortfall. Avoid sharing account numbers here. Which payment is most urgent?", "Review expenses", "personal"),
    ("relationship", r"relationship|argument|friendship|family conflict|work conflict|bully\w*|lonely|grief",
     "Give yourself time to process what happened. If a conversation feels safe, describe the situation and how it affected you, then listen to the other person's view. Reach out to someone you trust for support.",
     "Decide what you need from the next interaction before starting it. Would a conversation, some space, or support from someone you trust help most?", "Personal check-in", "personal"),
    ("tech", r"laptop|computer|wi-?fi|internet|software|device|app (?:crash\w*|is|won.t)",
     "Note the exact error and when it occurs. Check power or network connections, then restart the affected app or device if safe. If it continues, check whether the issue happens on another device or connection.",
     "Change one thing at a time so you can identify the cause. What device are you using and what error do you see?", "Troubleshoot issue", "personal"),
    ("health", r"fever|sick|illness|pain|stomach ache|dizz\w*|nausea|injur\w*|feeling unwell",
     "Rest if possible and contact a healthcare professional for advice, especially if symptoms persist or worsen. Seek urgent help for severe symptoms. I cannot diagnose the cause.",
     "A clinician can assess symptoms in context. When did they start, and are they getting worse?", "Rest or care time", "wellness"),
)


def normalize(message):
    """Recognize common spelling variants and a few everyday Roman Urdu phrases."""
    replacements = {
        r"\b(?:studing|studdying|studdy)\b": "studying",
        r"\b(?:focous|focas|foucs)\b": "focus",
        r"\b(?:stresed|stessed|stresd)\b": "stressed",
        r"\b(?:head ache|headach)\b": "headache",
        r"\b(?:neend nahi ati|neend nahi aati)\b": "cannot sleep",
        r"\b(?:sar dard|sir dard)\b": "headache",
        r"\b(?:tension hai|pareshan hun|pareshan hoon)\b": "stressed",
        r"\b(?:parhai|padhai)\b": "studying",
    }
    for pattern, value in replacements.items():
        message = re.sub(pattern, value, message, flags=re.I)
    return message


def clean_history(value):
    if not isinstance(value, list):
        return []
    return [{"role": item["role"], "content": item["content"][:1000]}
            for item in value[-8:] if isinstance(item, dict)
            and item.get("role") in ("user", "assistant")
            and isinstance(item.get("content"), str)]


def match_topic(message):
    message = normalize(message)
    matches = [topic for topic in TOPICS if re.search(r"\b(?:" + topic[1] + r")\b", message, re.I)]
    return next((topic for topic in matches if topic[0] == "headache"), matches[0] if matches else None)


ALTERNATIVES = {
    "motivation": "Try a two-minute start. Write down the smallest action and choose when to take a break. If you are drained, make room for rest first.",
    "procrastination": "If five minutes still feels hard, reduce the task to opening the file and writing one sentence. Put the next action somewhere visible.",
    "focus": "Try a shorter block of five or ten minutes. Put your phone out of reach and write down the single thing you want to finish.",
    "sleep": "Try keeping a brief sleep diary with bedtime, wake time, and how rested you feel. Bring persistent problems to a healthcare professional.",
    "stress": "Try naming one thing you can control today and one thing you can ask someone to help with. Take the next step at a manageable pace.",
    "study": "For example, read one section, close the notes, and explain it aloud from memory. Check the explanation and revisit the missing parts.",
    "time": "Try choosing just one essential task for the next available block. Write down what can wait or needs a new deadline.",
    "tech": "Try reproducing the issue once and recording the exact error. If it only happens on one device or network, that helps narrow the cause.",
    "money": "Make two lists for this month, essential payments and available income. Compare the totals and contact a provider early if there is a gap.",
    "relationship": "Write down what happened, how you felt, and what you need. You can use those notes to prepare for a conversation if it feels safe.",
    "headache": "If the pain is sudden and severe, seek urgent care. For a new or persistent headache, contact a healthcare professional for assessment.",
    "health": "Note when symptoms began and whether they are changing. Share that information with a healthcare professional, especially if symptoms worsen.",
}

EXPLANATIONS = {
    "motivation": "Motivation can vary with energy, clarity, and the size of the task. A small action gives you a concrete way to begin.",
    "procrastination": "A large or unclear task can feel hard to start. Making the first action concrete reduces the effort of getting started.",
    "focus": "Switching between tasks interrupts your attention. A quiet block gives you time to stay with one task and makes distractions easier to notice.",
    "sleep": "Regular sleep and wake times can support your body clock. Many factors affect sleep and energy, so persistent problems deserve professional advice.",
    "stress": "Stress can make several demands feel urgent at once. Separating the next manageable action from the rest can make the situation easier to approach.",
    "study": "Retrieving an answer from memory shows what you can recall. Checking it against your notes helps you identify what to practice next.",
    "time": "A priority list helps when time is limited because it makes deadlines and consequences visible before you choose what to do.",
    "tech": "Changing one thing at a time helps isolate the cause. Comparing another device or connection can show whether the issue is local or shared.",
}


CONCEPTS = (
    (r"database normalization|normalisation|normalization", "Database normalization organizes tables to reduce duplication and update problems. For example, store a department's name once in a Departments table and reference its ID from Employees."),
    (r"primary key", "A primary key uniquely identifies each row in a table. For example, StudentID can distinguish two students with the same name."),
    (r"foreign key", "A foreign key references a key in another table, helping keep related data consistent. For example, Orders.CustomerID can reference Customers.CustomerID."),
    (r"sql joins?|inner join|left join", "A JOIN combines related rows from tables. INNER JOIN returns matching rows on both sides. LEFT JOIN keeps every row from the left table, with NULLs for missing matches on the right."),
    (r"process scheduling|cpu scheduling", "CPU scheduling decides which ready process runs next. First-come, first-served uses arrival order. Round robin gives each ready process a time slice, then rotates it back into the queue if needed."),
    (r"deadlock", "A deadlock occurs when processes wait on resources held by one another. For example, one process holds a printer and waits for a scanner while another holds the scanner and waits for the printer."),
    (r"operating systems?|\bos\b", "An operating system manages hardware and provides services to programs. It handles work such as process scheduling, memory management, files, and device access."),
    (r"database|\bdbms\b", "A database stores organized information. A database management system (DBMS) lets you create, query, update, and control access to that information. A student records database is one example."),
    (r"recursion|recursive function", "Recursion solves a problem by calling the same function on a smaller input. It needs a base case to stop. For example, factorial of 3 is 3 × factorial of 2, continuing until factorial of 1 is 1."),
    (r"python list|lists? in python", "A Python list is an ordered, changeable collection. For example, scores = [70, 85] creates a list, and scores.append(90) adds another value."),
    (r"photosynthesis", "Photosynthesis is the process plants use to convert light energy, water, and carbon dioxide into sugars. Oxygen is released as a byproduct."),
)


def concept_answer(message):
    if not re.search(r"\b(what (?:is|are|does)|explain|define|difference between|how (?:does|do)|tell me about)\b", message, re.I):
        return None
    if re.search(r"\b(plan|schedule|prepare|study|studying)\b", message, re.I):
        return None
    lower = message.lower()
    if "primary key" in lower and "foreign key" in lower:
        return {"reply": "A primary key uniquely identifies a row in its own table. A foreign key references a key in a related table. For example, Customers.CustomerID can be the primary key and Orders.CustomerID the foreign key."}
    if "inner join" in lower and "left join" in lower:
        return {"reply": "INNER JOIN returns only rows with a match on both sides. LEFT JOIN also keeps unmatched rows from the left table, filling right-side columns with NULL."}
    return next(({"reply": answer} for pattern, answer in CONCEPTS
                 if re.search(r"\b(?:" + pattern + r")\b", message, re.I)), None)


def local_guidance(message, history):
    """Use recent user turns only to resolve short, ambiguous follow-ups."""
    explicit = match_topic(message)
    previous = [item["content"] for item in reversed(history) if item["role"] == "user"]
    short_time = re.search(r"\b(?:only|just|have)\s+(\d{1,2})\s*(?:minutes?|mins?)\b", message, re.I)
    if not explicit and previous and short_time and not re.search(r"\b(plan|schedule)\b", message, re.I):
        topic = next((match_topic(text) for text in previous if match_topic(text)), None)
        minutes = int(short_time[1])
        if topic and 1 <= minutes <= 14:
            actions = {
                "study": "Test yourself on one important topic, then check one gap in your notes.",
                "focus": "Silence notifications and work on one clearly defined action.",
                "stress": "Pause, then choose one manageable next step.",
                "sleep": "Use the time to wind down quietly before bed.",
            }
            action = actions.get(topic[0], "Choose the smallest useful next step and work on that alone.")
            return {"reply": f"With {minutes} minutes, keep the goal small. {action}"}
    if previous and re.fullmatch(r"\s*(yes|no|yes i am|no i am not|i am safe|i.m safe)[.! ]*", message, re.I):
        from .ai import issue_type
        if issue_type(previous[0]) == "urgent":
            return {"reply": "If you are in immediate danger, call local emergency services now and ask someone nearby for help. If you are safe for now, contact someone you trust or an appropriate healthcare professional for support."}
    if explicit:
        topic, followup = explicit, False
    elif re.fullmatch(r"\s*(why|how|how so|what next|more|tell me more|explain|what should i do|give me steps|give me an example|can you give an example|i tried that|that didn.t work|it didn.t work|any alternatives)[?!. ]*", message, re.I):
        topic = next((match_topic(text) for text in previous if match_topic(text)), None)
        followup = True
    else:
        return None
    if not topic:
        return None
    # Explicit schedule requests continue through the scheduling workflow.
    if not followup and re.search(r"\b(reschedule|schedule|plan|show|list)\b", message, re.I):
        return None
    _, _, first, more, subject, kind = topic
    reply = more if followup or re.match(r"\s*(why|how so)\b", message, re.I) else first
    if re.match(r"\s*(why|how so)\b", message, re.I):
        reply = EXPLANATIONS.get(topic[0], more)
    if followup and re.search(r"tried|didn.t work|alternative|example|steps|what next|how", message, re.I):
        reply = ALTERNATIVES.get(topic[0], more)
    result = {"reply": reply}
    if not followup:
        result["reply"] += " Would you like to make time for this?"
        result["offer_schedule"] = {"subject": subject, "kind": kind, "suggested_minutes": 20}
    return result


def provider_reply(message, history):
    """Request a contextual answer when a provider is configured."""
    key = current_app.config.get("AI_API_KEY")
    if not key:
        return None
    try:
        response = requests.post(
            current_app.config["AI_API_URL"], headers={"Authorization": "Bearer " + key},
            json={"model": current_app.config["AI_MODEL"], "temperature": 0.3,
                  "messages": [{"role": "system", "content":
                      "You are Time Bot, a helpful personal assistant. Answer the specific question using the conversation context. Give practical steps and ask only relevant clarifying questions. For health topics offer general information, avoid diagnosis or prescriptions, and recommend appropriate professional help. Never claim to have changed a schedule. The app handles scheduling offers."}]
                      + history + [{"role": "user", "content": message}]}, timeout=15)
        response.raise_for_status()
        reply = response.json()["choices"][0]["message"]["content"].strip()
        return reply if reply and len(reply) <= 3000 else None
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError, AttributeError):
        current_app.logger.warning("AI provider unavailable; using local guidance.")
        return None
