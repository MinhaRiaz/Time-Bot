// Controls use individual records so changes do not overwrite other tabs.
let remFilter = "All";
let alarmItems = [];
let editingAlarm = null;
let taskOnly = false;
let initialTaskLink = new URLSearchParams(location.search).get("task");

async function alarmRequest(path = "", method = "GET", data) {
  const response = await fetch("/api/alarms" + path, {
    method, cache: "no-store", headers: { "Content-Type": "application/json" },
    body: data === undefined ? undefined : JSON.stringify(data)
  });
  if (response.redirected) throw new Error("Please sign in again.");
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Could not update alarm.");
  return result;
}

function alarmMessage(message, error = false) {
  const status = document.getElementById("alarm-action-status");
  status.textContent = message;
  status.style.color = error ? "#a12525" : "";
}

async function loadAlarms() {
  try {
    alarmItems = (await alarmRequest()).alarms;
    renderReminders();
    if (initialTaskLink !== null) {
      const id = initialTaskLink;
      initialTaskLink = null;
      const task = alarmItems.find(item => item.source === "Task" && String(item.id) === id);
      if (task) editRem(task);
      else alarmMessage("This task is unavailable or completed.", true);
    }
  } catch (error) { alarmMessage(error.message, true); }
}

function setRemTab(tab, button) {
  taskOnly = false;
  remFilter = tab;
  document.querySelectorAll(".rem-tab").forEach(item => {
    const selected = item === button;
    item.setAttribute("aria-selected", String(selected));
    item.className = "rem-tab py-2 rounded-full font-label text-label-sm " +
      (selected ? "bg-surface-container-lowest text-on-surface shadow-sm" : "text-on-surface-variant");
  });
  renderReminders();
}

function showTaskAlarms() {
  setRemTab("All", document.querySelector(".rem-tab"));
  taskOnly = true;
  renderReminders();
  alarmMessage("Showing alarms linked to tasks.");
}

function openLinkTask() {
  const select = document.getElementById("link-task-select");
  select.replaceChildren();
  const tasks = alarmItems.filter(item => item.source === "Task");
  tasks.forEach(task => {
    const option = document.createElement("option");
    option.value = task.id;
    option.textContent = task.title + (task.enabled ? " (alarm on)" : "");
    select.append(option);
  });
  const updateTime = () => {
    const task = tasks.find(item => String(item.id) === select.value);
    document.getElementById("link-task-time").value = task?.time || "30m before";
  };
  select.onchange = updateTime;
  updateTime();
  document.getElementById("link-task-save").disabled = !tasks.length;
  document.getElementById("link-task-error").textContent = tasks.length ? "" : "Create a pending task first.";
  document.getElementById("link-task-modal").hidden = false;
}

function closeLinkTask() { document.getElementById("link-task-modal").hidden = true; }

document.getElementById("link-task-form").addEventListener("submit", async event => {
  event.preventDefault();
  const button = document.getElementById("link-task-save");
  const id = document.getElementById("link-task-select").value;
  if (!id) return;
  button.disabled = true;
  try {
    await alarmRequest("/task/" + id, "PATCH", {
      action: "edit", time: document.getElementById("link-task-time").value, enabled: true
    });
    closeLinkTask();
    alarmMessage("Task alarm linked.");
    await loadAlarms();
  } catch (error) {
    document.getElementById("link-task-error").textContent = error.message;
  } finally { button.disabled = false; }
});

function dayInputs() { return [...document.querySelectorAll("#rem-days input")]; }
function selectedDays() { return dayInputs().filter(input => input.checked).map(input => Number(input.value)); }
function savedDays(item) {
  if (item.freq === "Custom" && Array.isArray(item.weekdays)) return item.weekdays;
  if (item.freq === "Weekly" && Number.isInteger(item.weekday)) return [item.weekday];
  const names = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
  const words = String(item.detail || "").toLowerCase().match(/[a-z]+/g) || [];
  const days = names.map((name, i) => words.some(w => w.startsWith(name)) ? i : -1).filter(i => i >= 0);
  return item.freq === "Weekly" ? (days.length ? days.slice(0, 1) : [6]) : days;
}

function renderReminders() {
  const wrap = document.getElementById("reminders-list");
  wrap.replaceChildren();
  const list = alarmItems.filter(item => (!taskOnly || item.source === "Task") && (remFilter === "All" || item.freq === remFilter));
  if (!list.length) {
    const empty = document.createElement("p");
    empty.className = "bg-surface-container-low rounded-xl p-4";
    empty.textContent = "No alarms in this view. Use Add reminder to create one.";
    wrap.append(empty);
    return;
  }
  list.forEach(item => {
    const card = document.createElement("article");
    card.className = "bg-surface-container-lowest rounded-2xl p-4 border border-outline-variant flex flex-col gap-3";
    const title = document.createElement("h2");
    title.className = "font-headline text-title-md";
    title.textContent = item.title;
    const info = document.createElement("p");
    const daysMissing = item.source === "Reminder" && item.freq === "Custom" && !savedDays(item).length;
    info.textContent = [item.source, item.freq, item.time || "No alarm time", item.detail,
      daysMissing ? "Choose days to activate alarm" : item.enabled ? "Alarm on" : "Alarm off"].filter(Boolean).join(" · ");
    const actions = document.createElement("div");
    actions.className = "flex flex-wrap gap-2";
    function action(label, callback) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "bg-secondary-container rounded-full px-4 py-2";
      button.textContent = label;
      button.onclick = async () => {
        button.disabled = true;
        try { await callback(); } catch (error) { alarmMessage(error.message, true); }
        finally { button.disabled = false; }
      };
      actions.append(button);
    }
    const snoozed = item.snoozedUntil > Date.now();
    action(item.enabled ? "Turn off" : "Turn on", () => changeAlarm(item, { action: "toggle", enabled: !item.enabled }));
    action("Edit alarm", () => editRem(item));
    action(snoozed ? "Cancel snooze" : "Snooze 15m", () => changeAlarm(item, { action: snoozed ? "unsnooze" : "snooze" }));
    if (item.source === "Reminder") {
      action("Delete", async () => {
        if (!window.confirm("Delete this reminder?")) return;
        await alarmRequest("/reminder/" + item.id, "DELETE");
        alarmMessage("Reminder deleted.");
        await loadAlarms();
      });
    } else {
      const link = document.createElement("a");
      link.href = "/tasks?edit=" + item.id;
      link.className = "text-primary underline";
      link.textContent = "Edit task";
      actions.append(link);
    }
    card.append(title, info);
    if (snoozed) {
      const note = document.createElement("p");
      note.textContent = "Snoozed until " + new Date(item.snoozedUntil).toLocaleTimeString();
      card.append(note);
    }
    card.append(actions);
    wrap.append(card);
  });
}

async function changeAlarm(item, data) {
  const kind = item.source === "Task" ? "task" : "reminder";
  await alarmRequest("/" + kind + "/" + item.id, "PATCH", data);
  alarmMessage("Alarm updated.");
  await loadAlarms();
}

function updateRemDays() {
  const freq = document.getElementById("r-freq").value;
  document.getElementById("rem-days-label").hidden = freq === "Daily";
  const inputs = dayInputs();
  if (freq === "Weekly" && selectedDays().length !== 1) inputs.forEach(input => input.checked = input.value === "6");
  inputs.forEach(input => input.onchange = () => {
    if (freq === "Weekly" && input.checked) inputs.forEach(other => { if (other !== input) other.checked = false; });
  });
  document.getElementById("rem-days-help").textContent = freq === "Custom" ? "Select all days you want an alarm." : "Select one day each week.";
}

function openRemModal() {
  editingAlarm = null;
  document.getElementById("r-title").required = true;
  document.getElementById("r-time").required = true;
  document.getElementById("task-alarm-time").required = false;
  document.getElementById("rem-form-error").textContent = "";
  document.getElementById("save-reminder").textContent = "Save reminder";
  document.getElementById("rem-modal-title").textContent = "New Reminder";
  document.getElementById("reminder-fields").hidden = false;
  document.getElementById("task-alarm-fields").hidden = true;
  document.getElementById("r-title").value = "";
  document.getElementById("r-time").value = "08:00";
  document.getElementById("r-freq").value = "Daily";
  dayInputs().forEach(input => input.checked = input.value === "6");
  updateRemDays();
  document.getElementById("rem-modal").hidden = false;
}

function editRem(item) {
  editingAlarm = item;
  document.getElementById("rem-form-error").textContent = "";
  const task = item.source === "Task";
  document.getElementById("save-reminder").textContent = task ? "Save alarm" : "Save reminder";
  document.getElementById("rem-modal-title").textContent = task ? "Edit task alarm" : "Edit reminder";
  document.getElementById("reminder-fields").hidden = task;
  document.getElementById("task-alarm-fields").hidden = !task;
  document.getElementById("r-title").value = item.title;
  document.getElementById("r-title").required = !task;
  document.getElementById("r-time").required = !task;
  document.getElementById("task-alarm-time").required = task;
  document.getElementById("task-alarm-time").value = task ? item.time : "";
  document.getElementById("task-alarm-enabled").checked = task && item.enabled;
  if (!task) {
    const match = String(item.time).trim().match(/^(\d{1,2}):(\d{2})(?:\s*([AP]M))?$/i);
    let hour = match ? Number(match[1]) : 8;
    if (match?.[3]) hour = hour % 12 + (match[3].toUpperCase() === "PM" ? 12 : 0);
    document.getElementById("r-time").value = String(hour).padStart(2, "0") + ":" + (match?.[2] || "00");
    document.getElementById("r-freq").value = item.freq;
    updateRemDays();
    const days = savedDays(item);
    dayInputs().forEach(input => input.checked = days.includes(Number(input.value)));
  }
  document.getElementById("rem-modal").hidden = false;
}

function closeRemModal() { document.getElementById("rem-modal").hidden = true; }

async function saveReminder(event) {
  event.preventDefault();
  const freq = document.getElementById("r-freq").value;
  const days = selectedDays();
  if (editingAlarm?.source !== "Task" && freq !== "Daily" && !days.length) {
    document.getElementById("rem-days-help").textContent = "Select at least one day.";
    return;
  }
  const button = document.getElementById("save-reminder");
  button.disabled = true;
  try {
    if (editingAlarm?.source === "Task") {
      await alarmRequest("/task/" + editingAlarm.id, "PATCH", { action: "edit",
        time: document.getElementById("task-alarm-time").value,
        enabled: document.getElementById("task-alarm-enabled").checked });
    } else {
      const data = { title: document.getElementById("r-title").value.trim(),
        time: document.getElementById("r-time").value, freq, weekdays: days };
      if (editingAlarm) await alarmRequest("/reminder/" + editingAlarm.id, "PATCH", { ...data, action: "edit" });
      else await alarmRequest("", "POST", data);
    }
    closeRemModal();
    alarmMessage("Alarm saved.");
    await loadAlarms();
  } catch (error) {
    document.getElementById("rem-form-error").textContent = error.message;
  } finally { button.disabled = false; }
}

document.getElementById("r-freq").addEventListener("change", updateRemDays);
document.querySelectorAll(".rem-tab").forEach((tab, index, tabs) => {
  tab.addEventListener("keydown", event => {
    let next;
    if (event.key === "ArrowRight") next = (index + 1) % tabs.length;
    else if (event.key === "ArrowLeft") next = (index + tabs.length - 1) % tabs.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = tabs.length - 1;
    else return;
    event.preventDefault();
    tabs[next].focus();
    tabs[next].click();
  });
});
document.getElementById("rem-modal").addEventListener("click", event => {
  if (event.target.id === "rem-modal") closeRemModal();
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape") { closeRemModal(); closeLinkTask(); }
});
updateRemDays();
loadAlarms();
window.addEventListener("focus", loadAlarms);
