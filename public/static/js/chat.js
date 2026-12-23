let pendingClarification = null;
let pendingOffer = null;
let activeRequest = false;
let conversationTurns = [];
const thread = document.getElementById("chat-thread");

async function chatRequest(path, data) {
  const response = await fetch("/api" + path, {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify(data || {})
  });
  if (response.redirected) throw new Error("Please sign in again.");
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Could not complete the request.");
  return result;
}

function scrollChat() {
  window.scrollTo({top: document.body.scrollHeight, behavior: "smooth"});
}

function bubble(text, user = false) {
  const node = document.createElement("div");
  node.className = user
    ? "self-end max-w-[85%] bg-primary text-on-primary rounded-2xl p-3.5 shadow-sm"
    : "self-start max-w-[95%] bg-surface-container-lowest rounded-2xl p-3.5 border border-outline-variant shadow-sm";
  node.textContent = text;
  node.style.whiteSpace = "pre-line";
  thread.append(node);
  scrollChat();
  return node;
}

function makeButton(label, callback) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "rounded-full bg-primary text-on-primary px-4 py-2";
  button.textContent = label;
  button.onclick = callback;
  return button;
}

function localDate() {
  const d = new Date();
  return d.getFullYear() + "-" + String(d.getMonth()+1).padStart(2,"0") + "-" + String(d.getDate()).padStart(2,"0");
}

function offerSchedule(offer, parent) {
  pendingOffer = offer;
  const button = makeButton("Make a schedule", () => {
    button.remove();
    pendingOffer = null;
    scheduleForm(offer, parent);
  });
  parent.append(document.createElement("br"), button);
}

function scheduleForm(offer, parent) {
  const form = document.createElement("form");
  form.className = "flex flex-col gap-3 bg-surface-container-low rounded-xl p-3 mt-3";
  const heading = document.createElement("strong");
  heading.textContent = "Choose time for your plan";
  form.append(heading);
  function field(label, type, value) {
    const wrap = document.createElement("label");
    wrap.className = "flex flex-col gap-1";
    wrap.append(document.createTextNode(label));
    const input = document.createElement("input");
    input.type = type;
    input.value = value;
    input.required = true;
    input.className = "rounded-md bg-surface border border-outline-variant px-3 py-2";
    wrap.append(input);
    form.append(wrap);
    return input;
  }
  const title = field("Activity", "text", offer.subject);
  title.maxLength = 200;
  const duration = field("Minutes", "number", offer.suggested_minutes || 20);
  duration.min = 15;
  duration.max = 1440;
  const deadline = field("Complete by", "date", offer.deadline || localDate());
  deadline.min = localDate();
  const submit = makeButton("Preview schedule", () => {});
  submit.type = "submit";
  const cancel = makeButton("Cancel", () => form.remove());
  const error = document.createElement("p");
  error.setAttribute("role", "alert");
  form.append(error, submit, cancel);
  form.onsubmit = async event => {
    event.preventDefault();
    submit.disabled = true;
    error.textContent = "";
    try {
      const plan = await chatRequest("/proposals", {
        subject: title.value.trim(), duration: Number(duration.value),
        deadline: deadline.value, kind: offer.kind
      });
      form.remove();
      showPlan(plan);
    } catch (err) { error.textContent = err.message; }
    finally { submit.disabled = false; }
  };
  parent.append(form);
  scrollChat();
}

function formatMinute(n) {
  const h = Math.floor(n / 60);
  return (h % 12 || 12) + ":" + String(n % 60).padStart(2, "0") + (h < 12 ? " AM" : " PM");
}

function showPlan(plan) {
  const card = document.createElement("div");
  card.className = "bg-surface-container-lowest rounded-2xl p-4 border border-outline-variant flex flex-col gap-2";
  const title = document.createElement("strong");
  title.textContent = "Schedule preview";
  card.append(title);
  for (const slot of plan.slots) {
    const row = document.createElement("p");
    row.textContent = slot.date + " · " + formatMinute(slot.start) + " – " +
      formatMinute(slot.start + slot.minutes) + " · " + slot.title;
    card.append(row);
  }
  if (plan.unallocated) {
    const note = document.createElement("p");
    note.textContent = plan.unallocated + " minutes could not fit before the deadline.";
    card.append(note);
  }
  const status = document.createElement("p");
  status.setAttribute("role", "status");
  const actions = document.createElement("div");
  actions.className = "flex flex-wrap gap-2";
  async function decide(decision) {
    for (const button of actions.querySelectorAll("button")) button.disabled = true;
    try {
      const result = await chatRequest("/proposals/" + plan.id + "/" + decision);
      actions.remove();
      status.textContent = result.status === "Accepted" ? "Added to your schedule." : "No changes made.";
      if (result.status === "Accepted") {
        const link = document.createElement("a");
        link.href = "/planner?date=" + encodeURIComponent(plan.slots[0].date);
        link.textContent = "Open schedule";
        link.className = "text-primary underline";
        card.append(link);
      }
    } catch (err) {
      status.textContent = err.message;
      for (const button of actions.querySelectorAll("button")) button.disabled = false;
    }
  }
  if (plan.slots.length) actions.append(makeButton("Add to schedule", () => decide("accept")));
  actions.append(makeButton("Cancel", () => decide("reject")));
  card.append(actions, status);
  thread.append(card);
  scrollChat();
}

async function sendPreset(text) {
  document.getElementById("chat-input").value = text;
  await sendMessage(new Event("submit"));
}

async function sendMessage(event) {
  event.preventDefault();
  const input = document.getElementById("chat-input");
  const msg = input.value.trim();
  if (!msg || activeRequest) return;
  input.value = "";
  bubble(msg, true);
  if (pendingOffer && /^(yes|sure|okay|ok|please|yes please)[.! ]*$/i.test(msg)) {
    const offer = pendingOffer;
    pendingOffer = null;
    scheduleForm(offer, bubble("Let's choose a time."));
    return;
  }
  pendingOffer = null;
  const message = pendingClarification ? pendingClarification + ", " + msg : msg;
  pendingClarification = null;
  activeRequest = true;
  try {
    const result = await chatRequest("/chat", {message, history: conversationTurns.slice(-8)});
    conversationTurns.push({role: "user", content: msg}, {role: "assistant", content: result.reply});
    conversationTurns = conversationTurns.slice(-8);
    const node = bubble(result.reply);
    if (result.clarification) pendingClarification = result.clarification.message;
    if (result.offer_schedule) offerSchedule(result.offer_schedule, node);
    if (result.proposal) showPlan(result.proposal);
    if (result.path) {
      const link = document.createElement("a");
      link.href = result.path;
      link.textContent = " Open page";
      link.className = "text-primary underline";
      node.append(link);
    }
  } catch (err) { bubble(err.message); }
  finally { activeRequest = false; }
}

function clearConversation() {
  if (activeRequest) return;
  conversationTurns = [];
  pendingClarification = null;
  pendingOffer = null;
  thread.replaceChildren();
  bubble("Tell me what you would like help with.");
}
