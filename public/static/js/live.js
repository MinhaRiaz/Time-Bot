// Connect the Stitch screens to the scheduling and reasoning services.
async function api(path, method = "GET", body) {
  const response = await fetch("/api" + path, {
    method, headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Request failed.");
  return data;
}
function text(value) { return TimeBot.escape(value); }
function showError(error) {
  const box = document.createElement("p");
  box.className = "preview-note";
  box.setAttribute("role", "alert");
  box.textContent = error.message;
  (document.querySelector("main") || document.body).prepend(box);
}
function formatTime(n) {
  return (Math.floor(n / 60) % 12 || 12) + ":" + String(n % 60).padStart(2, "0") + (n < 720 ? " AM" : " PM");
}
document.querySelectorAll(".preview-note").forEach(node => node.remove());

if (location.pathname === "/chat") {
  const thread = document.getElementById("chat-thread");
  thread.replaceChildren();
  function bubble(message, user = false) {
    const el = document.createElement("div");
    el.className = user
      ? "self-end max-w-[85%] bg-primary text-on-primary rounded-2xl p-3.5"
      : "self-start max-w-[85%] bg-surface-container-lowest rounded-2xl p-3.5 border border-outline-variant";
    el.textContent = message;
    thread.append(el);
    return el;
  }
  let pendingClarification = null;
  bubble("Ask me about your time, tasks, or study plans. I’ll suggest options based on your question.");
  window.sendMessage = async function(event) {
    event.preventDefault();
    const input = document.getElementById("chat-input");
    const message = input.value.trim();
    if (!message) return;
    input.value = "";
    bubble(message, true);
    try {
      const isNewQuestion = /[?]$|^(how|what|why|plan|schedule|show|list|reschedule|can you)\b/i.test(message);
      let requestMessage = message;
      if (pendingClarification && !isNewQuestion) {
        const field = pendingClarification.field;
        const answer = field === "subject" ? "subject: " + message : message;
        requestMessage = pendingClarification.message + ", " + answer;
      }
      pendingClarification = null;
      const result = await api("/chat", "POST", { message: requestMessage });
      pendingClarification = result.clarification || null;
      const response = bubble(result.reply);
      if (result.proposal) {
        const link = document.createElement("a");
        link.href = "/schedule/proposal?id=" + result.proposal.id;
        link.className = "text-primary underline";
        link.textContent = "Review proposal";
        response.append(document.createElement("br"), link);
      } else if (["/tasks", "/reminders"].includes(result.path)) {
        const link = document.createElement("a");
        link.href = result.path;
        link.className = "text-primary underline";
        link.textContent = result.path === "/tasks" ? "Open Tasks" : "Open Reminders";
        response.append(document.createElement("br"), link);
      }
      response.scrollIntoView({ block: "center" });
    } catch (error) { bubble(error.message); }
  };
}

if (location.pathname === "/expert") {
  const main = document.querySelector("main");
  let evaluationMessage = "";
  async function renderExpert(run = false) {
    const oldSearch = document.querySelector('[aria-label="Search rules"]')?.value || "";
    const oldGroup = document.querySelector('[aria-label="Filter rule category"]')?.value || "All categories";
    const oldStatus = document.querySelector('[aria-label="Filter rule status"]')?.value || "All statuses";
    const scroll = window.scrollY;
    if (run) {
      const result = await api("/expert/evaluate", "POST", {});
      evaluationMessage = "Evaluated " + result.rules.length + " rules at " + new Date().toLocaleTimeString() + ".";
    }
    const { rules, history, knowledge } = await api("/expert");
    const active = rules.filter(r => r.status === "Activated").length;
    main.innerHTML = '<section class="bg-surface-container-lowest rounded-2xl p-5 border border-outline-variant flex flex-col gap-3">' +
      '<h2 class="font-headline text-title-lg">Inference engine</h2>' +
      '<p>Forward rule evaluation over your saved tasks and routine.</p>' +
      '<div class="grid grid-cols-2 gap-3"><div class="bg-primary-soft rounded-xl p-3">Rules · ' + rules.length +
      '</div><div class="bg-secondary-container rounded-xl p-3">Activated · ' + active +
      '</div><div class="bg-surface-container-low rounded-xl p-3">Not triggered · ' +
      rules.filter(r => r.status === "Not Triggered").length + '</div><div class="bg-surface-container-low rounded-xl p-3">Disabled · ' +
      rules.filter(r => r.status === "Disabled").length + '</div></div>' +
      '<button id="evaluate" class="bg-primary text-on-primary rounded-full p-3">Evaluate rules</button><p id="evaluation-status" role="status" aria-live="polite"></p></section>' +
      '<section class="bg-secondary-container rounded-2xl p-4"><h2 class="font-headline text-title-lg">Knowledge base</h2>' +
      '<p>' + knowledge.tasks + ' tasks · ' + knowledge.weekly_activities + ' weekly activities</p>' +
      '<details><summary>Inspect facts</summary><p>' + text(knowledge.fixed.join(", ") || "No fixed commitments") +
      '</p><p>' + text(knowledge.deadlines.join("; ") || "No deadlines") + '</p></details></section>' +
      '<h2 class="font-headline text-title-lg">Rule base</h2><div id="live-rules" class="flex flex-col gap-3"></div>' +
      '<details class="bg-surface-container-lowest rounded-xl p-4"><summary>Execution history</summary><div id="live-history" class="flex flex-col gap-2"></div></details>' +
      '<a class="bg-primary text-on-primary rounded-full p-3 text-center" href="/schedule/proposal">Create a proposal</a>';
    document.getElementById("evaluation-status").textContent = evaluationMessage || "Showing current rule conditions. Evaluate to record a new result.";
    document.getElementById("evaluate").onclick = async event => {
      const button = event.currentTarget;
      const status = document.getElementById("evaluation-status");
      button.disabled = true;
      button.textContent = "Evaluating...";
      status.textContent = "Checking your saved tasks and routine...";
      try { await renderExpert(true); }
      catch (error) {
        status.textContent = "Evaluation failed: " + error.message;
        button.disabled = false;
        button.textContent = "Evaluate rules";
      }
    };
    const list = document.getElementById("live-rules");
    const filters = document.createElement("div");
    filters.className = "rule-filters";
    const search = document.createElement("input");
    search.type = "search";
    search.placeholder = "Search rules";
    search.setAttribute("aria-label", "Search rules");
    const group = document.createElement("select");
    group.setAttribute("aria-label", "Filter rule category");
    ["All categories", ...new Set(rules.map(r => r.group).filter(Boolean))].forEach(value => {
      const option = document.createElement("option");
      option.textContent = value;
      group.append(option);
    });
    const status = document.createElement("select");
    status.setAttribute("aria-label", "Filter rule status");
    ["All statuses", "Activated", "Not Triggered", "Disabled"].forEach(value => {
      const option = document.createElement("option");
      option.textContent = value;
      status.append(option);
    });
    const count = document.createElement("span");
    filters.append(search, group, status, count);
    list.before(filters);
    search.value = oldSearch;
    group.value = oldGroup;
    status.value = oldStatus;
    function filterCards() {
      let shown = 0;
      list.querySelectorAll(".rule-card").forEach(card => {
        const match = card.textContent.toLowerCase().includes(search.value.toLowerCase())
          && (group.value === "All categories" || card.dataset.group === group.value)
          && (status.value === "All statuses" || card.dataset.status === status.value);
        card.hidden = !match;
        if (match) shown++;
      });
      count.textContent = shown + " of " + rules.length + " rules";
    }
    search.addEventListener("input", filterCards);
    group.addEventListener("change", filterCards);
    status.addEventListener("change", filterCards);
    rules.sort((a, b) => a.id.localeCompare(b.id)).forEach(rule => {
      const card = document.createElement("article");
      card.className = "rule-card bg-surface-container-lowest rounded-xl p-4 border border-outline-variant flex flex-col gap-2";
      card.dataset.group = rule.group || "Core";
      card.dataset.status = rule.status;
      card.innerHTML = '<strong class="text-primary">' + text(rule.id) + ' · ' + text(rule.status) + '</strong>' +
        '<p>' + text(rule.condition) + '</p><p>Recommendation: ' + text(rule.action) + '</p>' +
        '<p class="text-on-surface-variant text-body-sm">Evidence: ' + text(rule.trigger) + '</p>';
      const button = document.createElement("button");
      button.className = "text-primary text-left underline";
      button.textContent = rule.status === "Disabled" ? "Enable rule" : "Disable rule";
      button.onclick = async () => {
        try {
          await api("/expert/rules/" + rule.id, "PUT", { enabled: rule.status === "Disabled" });
          await renderExpert(false);
        } catch (error) { showError(error); }
      };
      card.append(button);
      list.append(card);
    });
    filterCards();
    window.scrollTo(0, scroll);
    const historyList = document.getElementById("live-history");
    history.forEach(row => {
      const p = document.createElement("p");
      p.className = "bg-tertiary-container rounded-xl p-3 text-body-sm";
      p.textContent = row.id + " · " + row.status + " · " + new Date(row.timestamp).toLocaleString() + " — " + row.decision;
      historyList.append(p);
    });
  }
  renderExpert(false).catch(showError);
}

if (location.pathname === "/schedule/proposal") {
  const main = document.querySelector("main");
  const id = new URLSearchParams(location.search).get("id");
  async function displayPlan(plan) {
    main.innerHTML = '<section class="bg-surface-container-lowest rounded-2xl p-5 border border-outline-variant flex flex-col gap-3">' +
      '<h2 class="font-headline text-title-lg">Proposed schedule</h2><p>' + text(plan.request.subject) + ' · ' +
      text(plan.status) + '</p>' + plan.slots.map(s => '<div class="bg-secondary-container rounded-xl p-3">' +
        text(s.date) + ' · ' + formatTime(s.start) + ' · ' + s.minutes + ' min</div>').join("") +
      (plan.unallocated ? '<p>Unallocated: ' + plan.unallocated + ' minutes</p>' : '') +
      '<h3>Rule explanations</h3>' + plan.rules.map(r => '<p class="text-body-sm">' +
        text(r.id + " · " + r.action) + '</p>').join("") +
      (plan.priority_changes || []).map(p => '<p>Priority change · ' + text(p.title) + ' → High</p>').join("") +
      (plan.flexible_alternatives || []).map(p => '<p>Consider rescheduling · ' + text(p) + '</p>').join("") +
      '<details><summary>Protected commitments</summary>' + plan.protected.map(p =>
        '<p class="text-body-sm">' + text(p.date + " · " + p.title) + '</p>').join("") + '</details></section>';
    if (plan.status !== "Pending") return;
    const controls = document.createElement("div");
    controls.className = "grid grid-cols-2 gap-3";
    for (const choice of ["accept", "reject"]) {
      const button = document.createElement("button");
      button.className = "bg-primary text-on-primary rounded-full p-3";
      button.textContent = choice === "accept" ? "Accept" : "Reject";
      button.onclick = async () => {
        try {
          const result = await api("/proposals/" + plan.id + "/" + choice, "POST", {});
          await displayPlan({ ...plan, status: result.status });
        } catch (error) { showError(error); }
      };
      controls.append(button);
    }
    main.append(controls);
  }
  if (id) api("/proposals/" + encodeURIComponent(id)).then(displayPlan).catch(showError);
  else {
    main.innerHTML = '<form id="proposal-form" class="bg-surface-container-lowest rounded-2xl p-5 border border-outline-variant flex flex-col gap-3">' +
      '<h2 class="font-headline text-title-lg">Plan study time</h2>' +
      '<label>Subject<input name="subject" required class="w-full border border-outline-variant rounded-md p-3"></label>' +
      '<label>Duration in minutes<input name="duration" type="number" min="15" max="1440" value="90" required class="w-full border border-outline-variant rounded-md p-3"></label>' +
      '<label>Deadline<input name="deadline" type="date" required class="w-full border border-outline-variant rounded-md p-3"></label>' +
      '<button class="bg-primary text-on-primary rounded-full p-3">Generate proposal</button></form>';
    document.getElementById("proposal-form").onsubmit = async event => {
      event.preventDefault();
      const data = Object.fromEntries(new FormData(event.target));
      try { location.href = "/schedule/proposal?id=" + (await api("/proposals", "POST", data)).id; }
      catch (error) { showError(error); }
    };
  }
}

if (location.pathname === "/progress") {
  api("/report").then(report => {
    const main = document.querySelector("main");
    const percentage = report.total ? Math.round(report.completed / report.total * 100) : 0;
    main.innerHTML = '<section class="bg-primary-soft rounded-2xl p-5"><h2 class="font-headline text-title-lg">Weekly report</h2><p>' +
      report.completed + ' of ' + report.total + ' tasks completed (' + percentage + '%).</p></section>' +
      '<section class="grid grid-cols-2 gap-3"><div class="bg-secondary-container rounded-xl p-4">Study · ' +
      (report.study_minutes / 60).toFixed(1) + ' hrs</div><div class="bg-tertiary-container rounded-xl p-4">Pending assignments · ' +
      report.pending_assignments + '</div></section><section class="bg-surface-container-lowest rounded-2xl p-4 border border-outline-variant">' +
      '<h2 class="font-headline text-title-lg">Routine consistency</h2><p>' + report.routine.completed +
      ' of ' + report.routine.total + ' routine activities complete · ' + report.routine.exercise +
      ' exercise · ' + report.routine.breaks + ' breaks</p></section><section class="bg-surface-container-lowest rounded-2xl p-5 border border-outline-variant">' +
      '<h2 class="font-headline text-title-lg">Weekly productivity</h2><div class="flex items-end justify-between gap-2" style="height:160px">' +
      report.days.map((day, index) => '<div style="flex:1;text-align:center"><div style="height:' +
      Math.max(3, day.total ? day.completed / day.total * 120 : 0) +
      'px;background:#365641;border-radius:8px"></div>' + ["M","T","W","T","F","S","S"][index] + '</div>').join("") +
      '</div></section><p class="bg-primary-soft rounded-xl p-4">' +
      (percentage < 70 ? "Review pending tasks and schedule manageable study blocks." : "Keep a balanced routine and protect your breaks.") + '</p>';
  }).catch(showError);
}

