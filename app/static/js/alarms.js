// Sound requires a user gesture in each browser document.
(() => {
  const key = "timebot.alarmSound";
  let context;
  let checking = false;
  let panel;
  let audioPrompt;
  const seen = new Set();
  const RING_DURATION = 10 * 60 * 1000;
  const ringingKey = "timebot.ringing";
  const activeAlarms = new Map();
  const playing = new Set();
  let repeatTimer;
  const soundEnabled = () => localStorage.getItem(key) === "on";
  const notificationReady = () => "Notification" in window && Notification.permission === "granted";

  async function unlockSound() {
    const Audio = window.AudioContext || window.webkitAudioContext;
    if (!Audio) throw new Error("This browser does not support alarm sound.");
    if (!context) {
      context = new Audio();
      context.addEventListener("statechange", () => {
        updatePanel();
        updateAudioPrompt();
        if (context.state === "running") check();
      });
    }
    if (context.state !== "running") await context.resume();
    if (context.state !== "running") throw new Error("Click Test sound to activate audio.");
    updatePanel();
    updateAudioPrompt();
  }

  function updateAudioPrompt() {
    if (!soundEnabled() || context?.state === "running") {
      audioPrompt?.remove();
      audioPrompt = undefined;
      return;
    }
    if (audioPrompt) return;
    audioPrompt = document.createElement("div");
    audioPrompt.setAttribute("role", "status");
    audioPrompt.style.cssText = "position:fixed;bottom:76px;left:12px;right:12px;z-index:9999;background:#234b36;color:white;padding:12px;border-radius:12px;display:flex;align-items:center;gap:10px;justify-content:center";
    const label = document.createElement("span");
    label.textContent = "Alarm audio needs a click on this page.";
    const button = document.createElement("button");
    button.textContent = "Activate sound";
    button.style.cssText = "background:white;color:#234b36;padding:8px 12px;border-radius:8px";
    button.onclick = async () => {
      try { await unlockSound(); check(); }
      catch (error) { label.textContent = error.message; }
    };
    audioPrompt.append(label, button);
    document.body.append(audioPrompt);
  }

  function ring() {
    if (!context || context.state !== "running") return;
    const start = context.currentTime + 0.03;
    [0, 0.35, 0.7, 1.15, 1.5, 1.85].forEach(offset => {
      const oscillator = context.createOscillator();
      const volume = context.createGain();
      const t = start + offset;
      oscillator.type = "sine";
      oscillator.frequency.value = 880;
      volume.gain.setValueAtTime(0.001, t);
      volume.gain.exponentialRampToValueAtTime(0.18, t + 0.025);
      volume.gain.exponentialRampToValueAtTime(0.001, t + 0.23);
      oscillator.connect(volume);
      volume.connect(context.destination);
      playing.add(oscillator);
      oscillator.start(t);
      oscillator.stop(t + 0.25);
      oscillator.onended = () => { playing.delete(oscillator); oscillator.disconnect(); volume.disconnect(); };
    });
  }

  function stopPlayback() {
    clearInterval(repeatTimer);
    repeatTimer = undefined;
    for (const oscillator of playing) {
      try { oscillator.stop(); } catch (_) {}
    }
    playing.clear();
  }

  function stopAllAlarms() {
    for (const alarm of activeAlarms.values()) clearTimeout(alarm.timeout);
    activeAlarms.clear();
    sessionStorage.removeItem(ringingKey);
    stopPlayback();
  }

  function saveRinging() {
    const alarms = [...activeAlarms.values()].map(({ id, title, deadline }) => ({ id, title, deadline }));
    if (alarms.length) sessionStorage.setItem(ringingKey, JSON.stringify(alarms));
    else sessionStorage.removeItem(ringingKey);
  }

  function startAlarm(title, saved) {
    if (!soundEnabled()) return () => {};
    const id = saved?.id || String(Date.now()) + Math.random();
    const deadline = saved?.deadline || Date.now() + RING_DURATION;
    if (deadline <= Date.now()) return () => {};
    function stop() {
      const alarm = activeAlarms.get(id);
      if (!alarm) return;
      clearTimeout(alarm.timeout);
      activeAlarms.delete(id);
      saveRinging();
      if (!activeAlarms.size) stopPlayback();
    }
    activeAlarms.set(id, { id, title, deadline, timeout: setTimeout(stop, deadline - Date.now()) });
    saveRinging();
    if (!repeatTimer) {
      ring();
      repeatTimer = setInterval(() => {
        if (!soundEnabled()) { stopAllAlarms(); return; }
        const now = Date.now();
        for (const [key, alarm] of activeAlarms) {
          if (now >= alarm.deadline) {
            clearTimeout(alarm.timeout);
            activeAlarms.delete(key);
            saveRinging();
          }
        }
        if (!activeAlarms.size) stopPlayback();
        else ring();
      }, 2500);
    }
    return stop;
  }

  function updatePanel(message) {
    if (!panel) return;
    const state = panel.querySelector("[data-alarm-state]");
    state.textContent = message || (soundEnabled()
      ? (context?.state === "running" ? "Sound is ready." : "Sound is enabled. Click Test sound to activate it on this page.")
      : "Sound is off.");
    panel.querySelector("[data-sound]").textContent = soundEnabled() ? "Turn sound off" : "Turn sound on";
    const notify = panel.querySelector("[data-notify]");
    notify.textContent = !("Notification" in window) ? "Notification help"
      : notificationReady() ? "Test notification"
      : Notification.permission === "denied" ? "Notification help" : "Enable browser notifications";
  }

  function alertInPage(title, saved) {
    const stopAlarm = startAlarm(title, saved);
    const toast = document.createElement("div");
    toast.setAttribute("role", "alert");
    toast.style.cssText = "position:fixed;right:16px;top:16px;z-index:10000;max-width:calc(100vw - 32px);padding:16px;background:#234b36;color:white;border-radius:14px;box-shadow:0 4px 20px #0004;display:flex;gap:12px;align-items:center";
    const label = document.createElement("strong");
    label.textContent = "Time Bot reminder · " + title;
    const close = document.createElement("button");
    close.textContent = "Dismiss";
    close.style.cssText = "background:white;color:#234b36;padding:6px 10px;border-radius:8px";
    close.onclick = () => { stopAlarm(); toast.remove(); };
    toast.append(label, close);
    document.body.append(toast);
    const remaining = saved ? Math.max(0, saved.deadline - Date.now()) : RING_DURATION;
    setTimeout(() => { stopAlarm(); toast.remove(); }, remaining);
  }

  async function deliverDue() {
      const response = await fetch("/api/reminders/due?delivery=ack", { cache: "no-store" });
      if (!response.ok || response.redirected) return;
      const data = await response.json();
      if (soundEnabled() && context?.state !== "running") return;
      const tokens = [];
      const titles = new Set();
      for (const reminder of data.reminders) {
        if (!seen.has(reminder.token)) {
          if (!titles.has(reminder.title)) {
            alertInPage(reminder.title);
            if (notificationReady()) {
              try { new Notification("Time Bot", { body: reminder.title }); } catch (_) {}
            }
            titles.add(reminder.title);
          }
          seen.add(reminder.token);
        }
        tokens.push(reminder.token);
      }
      if (tokens.length) {
        const ack = await fetch("/api/reminders/ack", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ tokens })
        });
        if (ack.ok && !ack.redirected) tokens.forEach(token => seen.delete(token));
      }
  }

  async function check() {
    if (checking || (soundEnabled() ? context?.state !== "running" : !notificationReady())) return;
    checking = true;
    try {
      if (navigator.locks) {
        await navigator.locks.request("timebot.reminder-delivery", { ifAvailable: true }, lock => lock ? deliverDue() : undefined);
      } else await deliverDue();
    } catch (_) { /* Retry on the next check. */ }
    finally { checking = false; }
  }

  if (location.pathname === "/reminders") {
    panel = document.createElement("section");
    panel.className = "bg-surface-container-lowest rounded-2xl p-5 border border-outline-variant flex flex-col gap-3";
    panel.innerHTML = '<h2 class="font-headline text-title-lg">Alarm settings</h2>' +
      '<p>Alarms repeat for up to 10 minutes. Dismiss the reminder to stop early. Keep Time Bot open and your device volume on.</p>' +
      '<p>Browsers may pause background tabs.</p>' +
      '<p data-alarm-state role="status" aria-live="polite"></p>' +
      '<div class="flex flex-wrap gap-2">' +
      '<button type="button" data-sound class="bg-primary text-on-primary rounded-full px-4 py-2"></button>' +
      '<button type="button" data-test class="bg-secondary-container rounded-full px-4 py-2">Test sound</button>' +
      '<button type="button" data-notify class="bg-secondary-container rounded-full px-4 py-2"></button></div>';
    document.querySelector("main")?.prepend(panel);
    panel.querySelector("[data-sound]").onclick = async () => {
      try {
        if (soundEnabled()) {
          localStorage.setItem(key, "off");
          stopAllAlarms();
          updatePanel();
          updateAudioPrompt();
        } else {
          await unlockSound();
          localStorage.setItem(key, "on");
          updatePanel();
          check();
        }
      } catch (error) { updatePanel(error.message); }
    };
    panel.querySelector("[data-test]").onclick = async () => {
      try {
        await unlockSound();
        ring();
        updatePanel(soundEnabled() ? "Sound is ready. Test alarm played." : "Test played. Turn sound on to hear reminders.");
      } catch (error) { updatePanel(error.message); }
    };
    panel.querySelector("[data-notify]").onclick = async () => {
      try {
        if (!("Notification" in window)) {
          updatePanel("This browser does not support notifications. Use alarm sound instead.");
        } else if (Notification.permission === "denied") {
          updatePanel("Open this site's browser settings and allow notifications, then return here.");
        } else if (notificationReady()) {
          new Notification("Time Bot", { body: "Test notification" });
          updatePanel("Test notification sent.");
        } else {
          const permission = await Notification.requestPermission();
          updatePanel(permission === "denied" ? "Allow notifications in your browser's site settings." : undefined);
          check();
        }
      } catch (_) { updatePanel("Browser notifications are unavailable here. Use alarm sound instead."); }
    };
    updatePanel();
  }

  async function restoreSound() {
    if (!soundEnabled() || context?.state === "running") return;
    try { await unlockSound(); check(); } catch (_) { updatePanel(); }
  }
  document.addEventListener("pointerdown", restoreSound, true);
  document.addEventListener("keydown", restoreSound, true);
  window.addEventListener("storage", () => {
    if (!soundEnabled()) stopAllAlarms();
    updatePanel();
    updateAudioPrompt();
    check();
  });
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) {
      if (soundEnabled() && context?.state !== "running") unlockSound().then(check).catch(updateAudioPrompt);
      else check();
    }
  });
  try {
    const saved = JSON.parse(sessionStorage.getItem(ringingKey) || "[]");
    sessionStorage.removeItem(ringingKey);
    if (soundEnabled() && Array.isArray(saved)) {
      saved.filter(alarm => alarm.deadline > Date.now()).forEach(alarm => alertInPage(alarm.title, alarm));
      if (activeAlarms.size) unlockSound().catch(() => {});
    }
  } catch (_) { sessionStorage.removeItem(ringingKey); }
  updateAudioPrompt();
  if (soundEnabled()) unlockSound().then(check).catch(updateAudioPrompt);
  check();
  setInterval(check, 15000);
})();
