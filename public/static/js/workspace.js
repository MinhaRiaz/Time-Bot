// Shared navigation and guidance for the signed-in workspace.
(() => {
  const pages = [
    ["Today", "/dashboard", "M3 10l9-7 9 7v10H3z M9 20v-7h6v7"],
    ["Tasks", "/tasks", "M9 6h12 M9 12h12 M9 18h12 M3 6l2 2 3-4 M3 12l2 2 3-4 M3 18l2 2 3-4"],
    ["Schedule", "/planner", "M4 6h16v15H4z M4 10h16 M8 3v5 M16 3v5"],
    ["Assistant", "/chat", "M4 4h16v12H9l-5 4z M8 9h8 M8 12h5"],
    ["Wellness", "/wellness", "M12 20S3 14 3 8a5 5 0 019-3 5 5 0 019 3c0 6-9 12-9 12z"],
    ["Insights", "/progress", "M4 20V4 M4 20h17 M8 16v-4 M13 16V8 M18 16V5"],
    ["Reminders", "/reminders", "M5 17h14l-2-4V9a5 5 0 00-10 0v4z M10 20h4"],
    ["Rules", "/expert", "M5 5h14v14H5z M8 9h8 M8 13h8 M8 16h4"],
    ["Profile", "/profile", "M12 12a4 4 0 100-8 4 4 0 000 8z M4 21a8 8 0 0116 0"]
  ];
  const path = location.pathname;
  const current = path === "/setup" ? "/profile" : path === "/schedule/proposal" ? "/planner" : path;
  function icon(d) {
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' + d + '"/></svg>';
  }
  function link(page) {
    const a = document.createElement("a");
    a.className = "workspace-link";
    a.href = page[1];
    a.innerHTML = icon(page[2]) + "<span>" + page[0] + "</span>";
    if (current === page[1]) a.setAttribute("aria-current", "page");
    return a;
  }
  function more(items) {
    const details = document.createElement("details");
    details.className = "workspace-more";
    const summary = document.createElement("summary");
    summary.innerHTML = icon("M4 12h.1 M12 12h.1 M20 12h.1") + "<span>More</span>";
    const menu = document.createElement("div");
    menu.className = "workspace-menu";
    items.forEach(p => menu.append(link(p)));
    details.append(summary, menu);
    return details;
  }
  document.querySelectorAll('nav[aria-label="Primary navigation"]').forEach(n => n.remove());
  const desktop = document.createElement("nav");
  desktop.className = "workspace-nav";
  desktop.setAttribute("aria-label", "Workspace navigation");
  const brand = document.createElement("a");
  brand.className = "workspace-brand";
  brand.href = "/dashboard";
  brand.innerHTML = '<span class="brand-mark">' + icon("M12 3a9 9 0 100 18 9 9 0 000-18z M12 7v5l4 2") + '</span><span>Time Bot</span>';
  const links = document.createElement("div");
  links.className = "workspace-links";
  pages.slice(0, 6).forEach(p => links.append(link(p)));
  links.append(more(pages.slice(6)));
  desktop.append(brand, links);
  document.body.prepend(desktop);
  const mobile = document.createElement("nav");
  mobile.className = "workspace-mobile";
  mobile.setAttribute("aria-label", "Mobile workspace navigation");
  pages.slice(0, 4).forEach(p => mobile.append(link(p)));
  mobile.append(more(pages.slice(4)));
  document.body.append(mobile);
  document.addEventListener("click", event => {
    document.querySelectorAll(".workspace-more[open]").forEach(d => {
      if (!d.contains(event.target)) d.open = false;
    });
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape") document.querySelectorAll(".workspace-more[open]").forEach(d => d.open = false);
  });

  const guides = {
    "/dashboard": ["Your daily overview", "See how your day is going. Open Tasks to edit work or Schedule to change activities."],
    "/tasks": ["Focus on your work", "Search or filter your list by date. Open a task to edit its deadline, priority or status."],
    "/planner": ["Plan your week", "Tasks and weekly activities appear together here and on Today."],
    "/chat": ["Ask for a plan", "Include a subject, duration and deadline. Review any suggested schedule before saving it."],
    "/wellness": ["Care for your routine", "Track water and review your meal, movement and sleep habits here."],
    "/progress": ["Review your patterns", "Weekly totals reflect completed tasks and your saved routine. Update tasks to refresh your report."],
    "/reminders": ["Stay on time", "Set a reminder time and frequency, then enable and test sound in Alarm settings."],
    "/profile": ["Your account", "Edit your personal details here. Your account protects this device’s saved workspace."],
    "/expert": ["How suggestions are made", "Inspect rule results and switch individual rules on or off."],
    "/setup": ["Set your routine", "Your wake, sleep and meal times help protect your daily schedule."],
    "/schedule/proposal": ["Review your proposal", "Check the suggested blocks and protected times before accepting or rejecting."]
  };
  const main = document.querySelector("main");
  if (!main || !guides[path]) return;
  const guide = document.createElement("aside");
  guide.className = "page-guide";
  const heading = document.createElement("strong");
  heading.textContent = guides[path][0];
  const description = document.createElement("span");
  description.textContent = guides[path][1];
  guide.append(heading, description);
  const actions = document.createElement("div");
  actions.className = "guide-actions";
  const tasks = TimeBot.load("tasks", []);
  const schedules = TimeBot.load("schedules", {});
  const reminders = TimeBot.load("reminders", []);
  const stats = {
    "/tasks": tasks.filter(t => t.status !== "Completed").length + " open tasks",
    "/planner": Object.values(schedules).reduce((n, day) => n + day.length, 0) + " weekly activities",
    "/reminders": reminders.filter(r => r.enabled).length + " enabled reminders"
  };
  if (stats[path]) {
    const stat = document.createElement("span");
    stat.className = "guide-stat";
    stat.textContent = stats[path];
    guide.append(stat);
  }
  function button(label, action) {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = label;
    b.addEventListener("click", action);
    actions.append(b);
  }
  if (path === "/tasks") {
    ["today", "all"].forEach(value => button(value === "today" ? "Due today" : "All dates", () => {
      const filter = document.getElementById("date-filter");
      filter.value = value;
      filter.dispatchEvent(new Event("change"));
    }));
  }
  if (path === "/chat") {
    ["Plan my day", "DBMS exam tomorrow, 3 hours"].forEach(prompt => button(prompt, () => {
      const input = document.getElementById("chat-input");
      input.value = prompt;
      input.focus();
    }));
  }
  if (path === "/profile") {
    const routine = document.createElement("a");
    routine.href = "/setup";
    routine.textContent = "Edit daily routine";
    actions.append(routine);
    button("Log out", async () => {
      try {
        const response = await fetch("/api/session");
        if (!response.ok) throw new Error("Please log in again.");
        const { csrf } = await response.json();
        const form = document.createElement("form");
        form.method = "POST";
        form.action = "/logout";
        const token = document.createElement("input");
        token.type = "hidden";
        token.name = "csrf";
        token.value = csrf;
        form.append(token);
        document.body.append(form);
        form.submit();
      } catch (error) { alert(error.message); }
    });
  }
  if (actions.childElementCount) guide.append(actions);
  if (["/chat", "/expert", "/progress", "/schedule/proposal"].includes(path)) {
    guide.classList.add("guide-outside");
    main.before(guide);
  }
  else main.prepend(guide);
})();
