(() => {
  let items = [];
  let filter = "all";
  let saving = false;
  let loaded = false;
  const list = document.getElementById("dashboard-schedule-list");
  const status = document.getElementById("today-status");
  const retry = document.getElementById("today-retry");
  const buttons = {
    completed: document.getElementById("completed-filter"),
    pending: document.getElementById("pending-filter")
  };

  async function request(path, method = "GET", data) {
    const response = await fetch("/api/today" + path, {
      method, cache: "no-store", headers: { "Content-Type": "application/json" },
      body: data === undefined ? undefined : JSON.stringify(data)
    });
    if (response.redirected) throw new Error("Please sign in again.");
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "Could not update today's progress.");
    return result;
  }

  function timeValue(value) {
    const match = String(value || "").match(/(\d{1,2}):(\d{2})\s*(AM|PM)?/i);
    if (!match) return 9999;
    let hour = Number(match[1]);
    if (match[3]) hour = hour % 12 + (match[3].toUpperCase() === "PM" ? 12 : 0);
    return hour * 60 + Number(match[2]);
  }

  function render() {
    const completed = items.filter(item => item.done).length;
    const pending = items.length - completed;
    const percent = items.length ? Math.round(completed * 100 / items.length) : 0;
    document.getElementById("completed-count").textContent = completed;
    document.getElementById("pending-count").textContent = pending;
    document.getElementById("progress-badge").textContent = percent + "%";
    const progress = document.getElementById("progress-bar");
    progress.style.width = percent + "%";
    progress.setAttribute("aria-valuenow", String(percent));
    document.getElementById("completed-bar").style.width = percent + "%";
    document.getElementById("pending-bar").style.width = (items.length ? 100 - percent : 0) + "%";
    Object.entries(buttons).forEach(([name, button]) => {
      button.setAttribute("aria-pressed", String(name === filter));
      button.style.outline = name === filter && name !== "all" ? "2px solid currentColor" : "";
    });
    document.getElementById("today-filter-label").textContent =
      filter === "all" ? "Showing all items" : "Showing " + filter + " items";
    list.replaceChildren();
    const visible = items.filter(item => filter === "all" || (filter === "completed" ? item.done : !item.done))
      .sort((a, b) => timeValue(a.time) - timeValue(b.time));
    if (!visible.length) {
      const empty = document.createElement("p");
      empty.className = "bg-surface-container-low rounded-xl p-4";
      empty.textContent = filter === "all" ? "No tasks or activities planned for today."
        : "No " + filter + " items today.";
      list.append(empty);
      if (filter === "completed") {
        const next = document.createElement("button");
        next.type = "button";
        next.className = "bg-secondary-container rounded-full px-4 py-2";
        next.textContent = "Show pending items";
        next.onclick = () => buttons.pending.click();
        list.append(next);
      }
    }
    visible.forEach(item => {
      const row = document.createElement("label");
      row.className = "bg-surface-container-lowest rounded-lg p-3.5 border border-outline-variant flex items-center gap-3 cursor-pointer";
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.checked = item.done;
      checkbox.disabled = saving;
      checkbox.className = "dash-check w-5 h-5 rounded text-primary";
      checkbox.setAttribute("aria-label", "Mark " + item.title + " completed");
      const description = document.createElement("span");
      description.className = "flex flex-col";
      const title = document.createElement("span");
      title.className = item.done ? "line-through opacity-70" : "";
      title.textContent = item.title;
      const detail = document.createElement("span");
      detail.className = "font-mono text-mono-sm text-on-surface-variant";
      detail.textContent = [item.time, item.tag || item.kind].filter(Boolean).join(" · ");
      description.append(title, detail);
      row.append(checkbox, description);
      checkbox.onchange = async () => {
        const previous = item.done;
        item.done = checkbox.checked;
        saving = true;
        render();
        status.textContent = "Saving progress...";
        try {
          await request("/" + item.kind + "/" + item.id, "PATCH", { done: item.done });
          status.textContent = "Progress saved.";
        } catch (error) {
          item.done = previous;
          status.textContent = error.message;
        } finally {
          saving = false;
          render();
        }
      };
      list.append(row);
    });
  }

  async function load() {
    if (saving) return;
    try {
      items = (await request("")).items;
      loaded = true;
      retry.hidden = true;
      status.textContent = "";
      render();
    } catch (error) {
      status.textContent = error.message;
      retry.hidden = false;
    }
  }
  Object.entries(buttons).forEach(([name, button]) => button.onclick = () => {
    filter = filter === name ? "all" : name;
    if (loaded) {
      render();
      if (name !== "all") list.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  });
  retry.onclick = load;
  window.addEventListener("focus", load);
  load();
})();
