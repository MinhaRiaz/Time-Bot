// Load the local SQLite state before the Stitch screen scripts run.
// Synchronous requests preserve the order of the existing screen handlers.
const TimeBotState = {};
function timeBotRequest(method, path, value) {
  const request = new XMLHttpRequest();
  request.open(method, path, false);
  if (value !== undefined) request.setRequestHeader("Content-Type", "application/json");
  request.send(value === undefined ? null : JSON.stringify(value));
  if (request.status < 200 || request.status >= 300) {
    let message;
    try { message = JSON.parse(request.responseText).error; } catch (_) {}
    throw new Error(message || "Database request failed (" + request.status + ").");
  }
  return JSON.parse(request.responseText);
}
try {
  Object.assign(TimeBotState, timeBotRequest("GET", "/api/state"));
  // Import edits made in Phase 4 once, when the database has no value yet.
  for (const key of ["tasks", "reminders", "schedules", "sundayItems", "sundayReminder", "profile", "routine", "glasses"]) {
    const old = localStorage.getItem("timebot." + key);
    if (!(key in TimeBotState) && old !== null) {
      const value = JSON.parse(old);
      timeBotRequest("PUT", "/api/state/" + key, value);
      TimeBotState[key] = value;
    }
  }
} catch (error) {
  console.error("Time Bot could not load saved data.", error);
}
const TimeBot = {
  load(key, fallback) {
    return Object.prototype.hasOwnProperty.call(TimeBotState, key) ? TimeBotState[key] : fallback;
  },
  save(key, value) {
    try {
      timeBotRequest("PUT", "/api/state/" + key, value);
      TimeBotState[key] = value;
    } catch (error) {
      console.error(error);
      let notice = document.getElementById("save-error");
      if (!notice) {
        notice = document.createElement("div");
        notice.id = "save-error";
        notice.setAttribute("role", "alert");
        notice.style.cssText = "position:fixed;top:12px;left:5%;width:90%;z-index:100;background:#ffdad6;color:#410002;padding:12px;border-radius:12px";
        document.body.append(notice);
      }
      notice.textContent = "Could not save your changes. Please check the server and try again.";
    }
  },
  escape(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    })[char]);
  }
};
