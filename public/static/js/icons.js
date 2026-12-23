// Small line icons used by the Stitch screens. Icons inherit the text color.
const timeBotIcons = {
  add: '<path d="M12 5v14M5 12h14"/>',
  arrow_back: '<path d="m12 19-7-7 7-7M5 12h14"/>',
  arrow_forward: '<path d="m12 5 7 7-7 7M5 12h14"/>',
  auto_awesome: '<path d="m12 3 2.1 6.9L21 12l-6.9 2.1L12 21l-2.1-6.9L3 12l6.9-2.1L12 3Z"/>',
  auto_fix_high: '<path d="m4 20 11-11 3 3L7 23M14 3v4M12 5h4M20 2v4M18 4h4"/>',
  bedtime: '<path d="M20 15.5A8.5 8.5 0 0 1 8.5 4 8.5 8.5 0 1 0 20 15.5Z"/>',
  calendar_today: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 3v4M17 3v4M3 10h18"/>',
  chat_bubble_outline: '<path d="M21 11a8 8 0 0 1-8 8H8l-5 3V11a9 9 0 0 1 18 0Z"/>',
  check_circle: '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
  checklist: '<path d="m3 6 2 2 3-4M10 6h11M3 13l2 2 3-4M10 13h11M10 20h11"/>',
  chevron_right: '<path d="m9 18 6-6-6-6"/>',
  close: '<path d="m6 6 12 12M18 6 6 18"/>',
  database: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0"/>',
  delete: '<path d="M4 7h16M9 7V4h6v3M7 7l1 14h8l1-14M10 10v8M14 10v8"/>',
  directions_walk: '<circle cx="13" cy="4" r="2"/><path d="m8 21 4-7 2 7M5 13l4-5 4 1 3 4 4 1M12 9l-1 5"/>',
  edit: '<path d="m4 20 4-1 12-12-3-3L5 16l-1 4ZM14 7l3 3"/>',
  event_note: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 3v4M17 3v4M3 10h18M7 14h10M7 17h7"/>',
  favorite_border: '<path d="M20 8c0-5-6-6-8-2-2-4-8-3-8 2 0 5 8 11 8 11s8-6 8-11Z"/>',
  help_outline: '<circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 0 1 6 0c0 2-3 2-3 5M12 17h.01"/>',
  home: '<path d="m3 11 9-8 9 8M5 10v10h5v-6h4v6h5V10"/>',
  insights: '<path d="M4 20h16M6 16l5-6 4 3 5-8M16 5h4v4"/>',
  logout: '<path d="M10 4H5v16h5M13 8l5 4-5 4M8 12h10"/>',
  memory: '<rect x="5" y="5" width="14" height="14" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3"/>',
  menu_book: '<path d="M3 5c4-1 6 0 9 2 3-2 5-3 9-2v14c-4-1-6 0-9 2-3-2-5-3-9-2V5ZM12 7v14"/>',
  notifications: '<path d="M18 9a6 6 0 0 0-12 0c0 6-3 7-3 9h18c0-2-3-3-3-9ZM9 20c1 2 5 2 6 0"/>',
  notifications_active: '<path d="M18 9a6 6 0 0 0-12 0c0 6-3 7-3 9h18c0-2-3-3-3-9ZM9 20c1 2 5 2 6 0M3 5l2-2M19 3l2 2"/>',
  pending_actions: '<path d="M4 6h10M4 11h7M4 16h5"/><circle cx="17" cy="15" r="5"/><path d="M17 12v3l2 1"/>',
  person: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-5 3-8 8-8s8 3 8 8"/>',
  psychology: '<path d="M10 21v-3c-4-1-6-4-6-8a8 8 0 0 1 16 0c0 3-2 5-4 7v4M8 9c2-3 4-2 5 0 2-2 4-1 5 1M9 13c2 1 4 1 5-1"/>',
  restaurant: '<path d="M5 3v6c0 3 5 3 5 0V3M7.5 3v18M19 3c-4 3-5 8-5 12h5M19 3v18"/>',
  rule: '<path d="m3 6 2 2 3-4M10 6h11M3 14l2 2 3-4M10 14h11"/>',
  schedule: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l4 3"/>',
  search: '<circle cx="10" cy="10" r="6"/><path d="m15 15 6 6"/>',
  send: '<path d="m3 4 19 8-19 8 4-8-4-8ZM7 12h15"/>',
  smart_toy: '<rect x="4" y="7" width="16" height="13" rx="3"/><path d="M12 3v4M8 12h.01M16 12h.01M9 16h6M2 11v5M22 11v5"/>',
  spa: '<path d="M12 20C5 20 2 15 3 9c5 0 8 3 9 8 1-5 4-8 9-8 1 6-2 11-9 11ZM12 17c-5-5-4-10 0-14 4 4 5 9 0 14Z"/>',
  task_alt: '<circle cx="12" cy="12" r="9"/><path d="m7 12 3 3 7-7"/>',
  tune: '<path d="M3 6h18M3 12h18M3 18h18M8 3v6M16 9v6M10 15v6"/>',
  warning: '<path d="m12 3 10 18H2L12 3ZM12 9v5M12 17h.01"/>',
  water_drop: '<path d="M12 3c-3 5-7 9-7 13a7 7 0 0 0 14 0c0-4-4-8-7-13Z"/>'
};

function renderTimeBotIcons(root = document) {
  const icons = [...root.querySelectorAll(".material-symbols-outlined")];
  if (root.matches?.(".material-symbols-outlined")) icons.push(root);
  icons.forEach(el => {
    const name = el.textContent.trim();
    if (!name || !timeBotIcons[name]) return;
    el.dataset.icon = name;
    el.setAttribute("aria-hidden", "true");
    el.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" width="100%" height="100%">' + timeBotIcons[name] + '</svg>';
  });
}
renderTimeBotIcons();
new MutationObserver(records => {
  records.forEach(record => {
    if (record.target.nodeType === 1 && record.target.matches(".material-symbols-outlined")) {
      renderTimeBotIcons(record.target);
    }
    record.addedNodes.forEach(node => {
      if (node.nodeType === 1) renderTimeBotIcons(node);
    });
  });
}).observe(document.body, { childList: true, subtree: true });
