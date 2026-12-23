// The planner displays the same dated tasks and weekly activities as Today.
(() => {
  const names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
  const short = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  const el = id => document.getElementById(id);
  let days = {};
  let selected = "";
  let anchor = "";
  let mode = "daily";
  let editing = null;
  let checklist = TimeBot.load("sundayItems", []);
  let showChecklist = false;
  let loadVersion = 0;
  let initialLoad = true;

  async function request(path, method = "GET", data) {
    const response = await fetch(path, {
      method, cache: "no-store", headers: { "Content-Type": "application/json" },
      body: data === undefined ? undefined : JSON.stringify(data)
    });
    if (response.redirected) throw new Error("Please sign in again.");
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "Could not update the schedule.");
    return result;
  }
  function message(value) { el("planner-status").textContent = value; }
  function element(tag, text, className) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (className) node.className = className;
    return node;
  }
  function button(label, action) {
    const node = element("button", label, "bg-secondary-container rounded-full px-3 py-2");
    node.type = "button";
    node.onclick = async () => {
      node.disabled = true;
      try { await action(); } catch (error) { message(error.message); }
      finally { node.disabled = false; }
    };
    return node;
  }
  function dateString(day) {
    return day.getFullYear() + "-" + String(day.getMonth() + 1).padStart(2, "0") + "-" + String(day.getDate()).padStart(2, "0");
  }
  function shift(value, amount) {
    const day = new Date(value + "T12:00:00");
    day.setDate(day.getDate() + amount);
    return dateString(day);
  }
  function indexOfDay(value) { return (new Date(value + "T12:00:00").getDay() + 6) % 7; }
  function timeNumber(value) {
    const match = String(value || "").match(/(\d{1,2}):(\d{2})\s*(AM|PM)?/i);
    if (!match) return 9999;
    let hour = Number(match[1]);
    if (match[3]) hour = hour % 12 + (match[3].toUpperCase() === "PM" ? 12 : 0);
    return hour * 60 + Number(match[2]);
  }
  async function loadWeek(value) {
    const version = ++loadVersion;
    try {
      const task = initialLoad && !value && new URLSearchParams(location.search).get("task");
      const date = initialLoad && !value && new URLSearchParams(location.search).get("date");
      initialLoad = false;
      const query = value ? "?date=" + value : task ? "?task=" + encodeURIComponent(task) : date ? "?date=" + encodeURIComponent(date) : "";
      const result = await request("/api/calendar/week" + query);
      if (version !== loadVersion) return;
      days = result.days;
      anchor = Object.keys(days)[0];
      selected = result.selected in days ? result.selected : anchor;
      render();
    } catch (error) { message(error.message); }
  }
  function render() {
    if (!anchor) return;
    const dates = Object.keys(days);
    el("week-label").textContent = new Date(dates[0] + "T12:00:00").toLocaleDateString(undefined, { month: "short", day: "numeric" }) +
      " – " + new Date(dates[6] + "T12:00:00").toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
    document.querySelectorAll(".day-btn").forEach((node, i) => {
      const active = dates[i] === selected;
      node.className = "day-btn flex flex-col items-center py-2 rounded-xl " + (active ? "bg-primary text-on-primary" : "text-on-surface-variant");
      node.setAttribute("aria-pressed", String(active));
      node.children[1].textContent = new Date(dates[i] + "T12:00:00").getDate();
    });
    el("day-strip").hidden = mode !== "daily";
    el("daily-section").hidden = mode !== "daily";
    el("weekly-section").hidden = mode !== "weekly";
    el("btn-view-daily").setAttribute("aria-selected", String(mode === "daily"));
    el("btn-view-weekly").setAttribute("aria-selected", String(mode === "weekly"));
    el("btn-view-daily").classList.toggle("bg-primary", mode === "daily");
    el("btn-view-daily").classList.toggle("text-on-primary", mode === "daily");
    el("btn-view-weekly").classList.toggle("bg-primary", mode === "weekly");
    el("btn-view-weekly").classList.toggle("text-on-primary", mode === "weekly");
    renderChecklist();
    if (mode === "weekly") renderWeek();
    else renderDay();
  }
  function entryCard(item) {
    const card = element("div", undefined, "bg-surface-container-lowest rounded-xl p-3 border border-outline-variant flex flex-col gap-2");
    card.append(element("strong", item.title), element("p", [item.time, item.tag, item.kind === "task" ? "Task" : "Weekly activity"].filter(Boolean).join(" · ")));
    if (item.kind === "task") {
      card.append(button("Delete task", async () => {
        if (!window.confirm("Delete this task and its linked reminders?")) return;
        await request("/api/calendar/task/" + item.id, "DELETE");
        message("Task deleted.");
        await loadWeek(selected);
      }));
    } else {
      card.append(button("Delete activity", () => removeActivity(item)));
    }
    return card;
  }
  function renderDay() {
    el("day-heading").textContent = names[indexOfDay(selected)] + " Schedule";
    const list = el("day-timeline");
    list.replaceChildren();
    const entries = [...(days[selected] || [])].sort((a, b) => timeNumber(a.time) - timeNumber(b.time));
    if (!entries.length) list.append(element("p", "No items scheduled for this day."));
    entries.forEach(item => list.append(entryCard(item)));
  }
  function renderWeek() {
    const list = el("weekly-grid");
    list.replaceChildren();
    Object.entries(days).forEach(([day, entries]) => {
      const card = element("section", undefined, "bg-surface-container-lowest rounded-xl p-4 border border-outline-variant flex flex-col gap-2");
      card.append(element("h3", names[indexOfDay(day)] + " · " + day, "font-headline text-title-md"));
      card.append(element("p", entries.length ? entries.map(i => i.title).join(" · ") : "No items scheduled."));
      card.append(button("Open day", () => { selected = day; mode = "daily"; render(); }));
      list.append(card);
    });
  }
  window.setPlannerView = value => { mode = value; render(); };
  window.selectDay = day => {
    if (!anchor) return;
    selected = shift(anchor, short.indexOf(day));
    render();
  };
  function openActivity(item = null) {
    editing = item;
    el("act-modal-title").textContent = item ? "Edit weekly activity" : "Add weekly activity";
    el("act-day").value = item ? short[indexOfDay(item.date)] : short[indexOfDay(selected || anchor)];
    el("act-title").value = item?.title || "";
    el("act-time").value = item?.time || "15:00";
    el("act-tag").value = item?.tag || "Study";
    el("delete-activity").hidden = !item;
    el("act-modal").hidden = false;
  }
  window.openActModal = () => { if (anchor) openActivity(); };
  window.closeActModal = () => { el("act-modal").hidden = true; };
  window.saveAct = async event => {
    event.preventDefault();
    const data = { title: el("act-title").value.trim(), day: el("act-day").value,
      time: el("act-time").value.trim(), tag: el("act-tag").value };
    try {
      await request("/api/calendar/" + (editing ? "activity/" + editing.id : "activity"), editing ? "PATCH" : "POST", data);
      window.closeActModal();
      message("Activity saved for " + data.day + ".");
      await loadWeek(selected);
    } catch (error) { message(error.message); }
  };
  async function removeActivity(item) {
    if (!item || !window.confirm("Delete this weekly activity from the shared schedule?")) return;
    try {
      await request("/api/calendar/activity/" + item.id, "DELETE");
      window.closeActModal();
      message("Activity deleted.");
      await loadWeek(selected);
    } catch (error) { message(error.message); }
  }
  el("delete-activity").onclick = () => removeActivity(editing);
  function renderChecklist() {
    const sunday = mode === "daily" && selected && indexOfDay(selected) === 6;
    el("sunday-prep-card").hidden = !sunday || (!checklist.length && !showChecklist);
    el("restore-sunday-prep").hidden = !sunday || !!checklist.length || showChecklist;
    const list = el("sunday-checklist");
    list.replaceChildren();
    checklist.forEach(item => {
      const row = element("div", undefined, "bg-surface-container-lowest rounded-xl p-3 flex items-center justify-between gap-2");
      row.append(element("span", item.label), button("Delete", async () => {
        if (!window.confirm("Delete this checklist item?")) return;
        const old = checklist;
        checklist = checklist.filter(x => x.id !== item.id);
        try { await saveChecklist(); renderChecklist(); } catch (error) { checklist = old; throw error; }
      }));
      list.append(row);
    });
  }
  async function saveChecklist() {
    await request("/api/state/sundayItems", "PUT", checklist);
    message("Sunday checklist saved.");
  }
  window.addSundayTask = async () => {
    const input = el("missing-prep-input");
    const label = input.value.trim();
    if (!label) return;
    const item = { id: Date.now(), label, status: "Pending" };
    checklist.push(item);
    try { await saveChecklist(); input.value = ""; renderChecklist(); }
    catch (error) { checklist = checklist.filter(x => x !== item); message(error.message); }
  };
  el("delete-sunday-prep").onclick = async () => {
    if (!window.confirm("Delete the Sunday preparation checklist? Scheduled activities will stay.")) return;
    const old = checklist;
    checklist = [];
    try { await saveChecklist(); showChecklist = false; renderChecklist(); }
    catch (error) { checklist = old; message(error.message); }
  };
  el("restore-sunday-prep").onclick = () => { showChecklist = true; renderChecklist(); el("missing-prep-input").focus(); };
  el("previous-week").onclick = () => loadWeek(shift(selected || anchor, -7));
  el("next-week").onclick = () => loadWeek(shift(selected || anchor, 7));
  el("current-week").onclick = () => loadWeek();
  window.addEventListener("focus", () => { if (selected) loadWeek(selected); });
  loadWeek();
})();
