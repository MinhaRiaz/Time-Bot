// Shared behavior for the interface previews.
document.addEventListener("keydown", event => {
  if (event.key !== "Escape") return;
  const modal = [...document.querySelectorAll('[id$="-modal"]')].find(el => !el.hidden);
  modal?.querySelector('button[aria-label*="Close"]')?.click();
});

const greeting = document.querySelector('header h1');
if (greeting && greeting.textContent.includes("Good Morning")) {
  const now = new Date();
  const hour = now.getHours();
  const profile = TimeBot.load("profile", { name: "there" });
  const period = hour < 12 ? "Morning" : hour < 18 ? "Afternoon" : "Evening";
  greeting.textContent = "Good " + period + ", " + profile.name.split(" ")[0] + "!";
  const date = greeting.previousElementSibling;
  if (date) date.textContent = now.toLocaleDateString("en-US", {
    weekday: "long", month: "short", day: "numeric"
  });
  const avatar = document.querySelector('header a[href="/profile"]');
  if (avatar && profile.name) {
    avatar.textContent = profile.name.trim().split(/\s+/).slice(0, 2).map(part => part[0].toUpperCase()).join("");
    avatar.setAttribute("aria-label", profile.name + " profile");
  }
}

const profileForm = document.querySelector('form[onsubmit*="saveProfile"]');
if (profileForm) {
  const profile = TimeBot.load("profile", null);
  if (profile) {
    document.getElementById("prof-name").textContent = profile.name;
    document.getElementById("prof-role").textContent = profile.role || "University Student";
    document.getElementById("p-name-in").value = profile.name;
    document.getElementById("p-role-in").value = profile.role || "University Student";
    const avatar = document.getElementById("profile-avatar");
    if (avatar) avatar.textContent = profile.name.trim().split(/\s+/).slice(0, 2).map(part => part[0].toUpperCase()).join("");
  }
  profileForm.addEventListener("submit", () => {
    TimeBot.save("profile", {
      name: document.getElementById("p-name-in").value.trim(),
      role: document.getElementById("p-role-in").value.trim()
    });
  }, true);
}

const setupForm = document.querySelector('form[onsubmit*="generateRoutine"]');
if (setupForm) {
  const nameField = setupForm.querySelector('input[type="text"]');
  setupForm.addEventListener("submit", () => {
    const name = setupForm.querySelector('input[type="text"]');
    if (name?.value.trim()) {
      const profile = TimeBot.load("profile", {});
      TimeBot.save("profile", { ...profile, name: name.value.trim() });
    }
    const fields = [...setupForm.querySelectorAll("input, select, textarea")];
    TimeBot.save("routine", fields.map(field => field.value));
  });
  const values = TimeBot.load("routine", null);
  if (values) [...setupForm.querySelectorAll("input, select, textarea")]
    .forEach((field, index) => { if (values[index] !== undefined) field.value = values[index]; });
  // The profile is authoritative. Older routine records may contain a sample name.
  if (nameField) nameField.value = TimeBot.load("profile", {}).name || "";
}

const quickForm = document.querySelector('form[onsubmit*="addQuickTask"]');
if (quickForm) {
  quickForm.addEventListener("submit", () => {
    const title = document.getElementById("quick-task-title").value.trim();
    if (!title) return;
    const tasks = TimeBot.load("tasks", window.TimeBotSeedTasks || []);
    tasks.unshift({
      id: Date.now(), title, desc: "", cat: "Personal", date: new Date().toLocaleDateString("en-US", { month: "short", day: "numeric" }),
      dateKey: "today", deadlineTag: "", time: document.getElementById("quick-task-time").value,
      dur: "45 min", flex: "Flexible", priority: "Medium", rem: "", remActive: false, repeat: "Once", status: "Pending"
    });
    TimeBot.save("tasks", tasks);
  }, true);
}

// Make the sample AI and expert screens clear about their current state.
if (["/chat", "/schedule/proposal", "/expert", "/progress"].includes(location.pathname)) {
  const note = document.createElement("p");
  note.className = "preview-note";
  note.textContent = "Interface preview · Example data shown. Live processing will be connected in a later phase.";
  const main = document.querySelector("main");
  if (main) main.before(note);
}

if (location.pathname === "/chat") {
  window.decideSchedule = function () {
    const row = document.getElementById("schedule-decision-row");
    const feedback = document.getElementById("decision-feedback");
    row.hidden = true;
    feedback.hidden = false;
    feedback.textContent = "This is a sample proposal. No schedule changes were saved.";
  };
  window.sendMessage = function (event) {
    event.preventDefault();
    const input = document.getElementById("chat-input");
    const message = input.value.trim();
    if (!message) return;
    const thread = document.getElementById("chat-thread");
    const user = document.createElement("div");
    user.className = "self-end max-w-[85%] bg-primary text-on-primary rounded-2xl p-3.5 shadow-sm";
    user.textContent = message;
    const reply = document.createElement("div");
    reply.className = "self-start max-w-[85%] bg-surface-container-lowest rounded-2xl p-3.5 border border-outline-variant";
    reply.textContent = "AI chat will be connected in Phase 8. You can manage tasks and activities using the navigation below.";
    thread.append(user, reply);
    input.value = "";
    reply.scrollIntoView({ block: "center" });
  };
}

if (location.pathname === "/schedule/proposal") {
  window.applyDecision = function (choice) {
    if (choice === "edit") {
      location.href = "/planner";
      return;
    }
    const status = document.getElementById("adaptive-status");
    status.hidden = false;
    status.textContent = choice === "accept"
      ? "Sample accepted for preview. Schedule saving will be connected in Phase 7."
      : "Sample rejected. Your schedule was unchanged.";
  };
}

const authForm = document.querySelector("#auth-modal form");
if (authForm) {
  authForm.innerHTML = '<p class="font-body text-body-md text-on-surface-variant">Account access will be added later. You can explore the interface now.</p><a id="auth-action" href="/" class="mt-2 w-full py-3 rounded-full bg-primary text-on-primary font-label text-label-lg text-center"><span id="auth-submit-label">Open dashboard</span></a>';
  const openModal = window.openAuthModal;
  window.openAuthModal = function (mode) {
    openModal(mode);
    document.getElementById("auth-action").href = mode === "signup" ? "/setup" : "/";
    document.getElementById("auth-submit-label").textContent = mode === "signup" ? "Set up routine" : "Open dashboard";
  };
}

if (location.pathname === "/profile") {
  const toggle = document.querySelector('[aria-label="Toggle Sunday preparation reminder"]');
  if (toggle) {
    const enabled = TimeBot.load("sundayReminder", true);
    toggle.setAttribute("aria-pressed", String(enabled));
    toggle.classList.toggle("bg-primary", enabled);
    toggle.classList.toggle("justify-end", enabled);
    toggle.classList.toggle("bg-surface-container-highest", !enabled);
    toggle.classList.toggle("justify-start", !enabled);
    toggle.addEventListener("click", () => {
      TimeBot.save("sundayReminder", toggle.getAttribute("aria-pressed") === "true");
    });
  }
  const welcome = document.querySelector('a[href="/welcome"]');
  if (welcome) welcome.querySelector("span:last-child").textContent = "Welcome screen";
  const help = [...document.querySelectorAll("button")].find(button => button.textContent.includes("Help & Support"));
  if (help) {
    help.removeAttribute("onclick");
    help.addEventListener("click", () => {
      const dialog = document.createElement("dialog");
      dialog.className = "help-dialog";
      dialog.innerHTML = '<h2>Time Bot help</h2><p>Use Tasks to organize work, Schedule to review your week, and Profile to adjust your routine.</p><form method="dialog"><button>Close</button></form>';
      document.body.append(dialog);
      dialog.addEventListener("close", () => dialog.remove(), { once: true });
      dialog.showModal();
    });
  }
}

const liveScript = document.createElement("script");
liveScript.src = "/static/js/live.js";
document.body.append(liveScript);

const alarmScript = document.createElement("script");
alarmScript.src = "/static/js/alarms.js";
document.body.append(alarmScript);
