// Track today's wellness checks separately from scheduled tasks.
(() => {
  const now = new Date();
  const today = [now.getFullYear(), String(now.getMonth() + 1).padStart(2, "0"),
    String(now.getDate()).padStart(2, "0")].join("-");
  let daily = TimeBot.load("wellnessDaily", null);
  if (!daily || daily.date !== today) {
    if (daily) {
      glasses = 0;
      renderWater();
    }
    daily = { date: today, checks: {} };
    TimeBot.save("wellnessDaily", daily);
  }
  document.querySelectorAll("main label:has(input[type=checkbox])").forEach(label => {
    const input = label.querySelector("input");
    const key = label.querySelector("span")?.textContent.trim();
    if (!key) return;
    input.checked = Boolean(daily.checks[key]);
    input.addEventListener("change", () => {
      daily.checks[key] = input.checked;
      TimeBot.save("wellnessDaily", daily);
    });
  });
})();
