(() => {
  let theme = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  try { theme = localStorage.getItem('talentlens-theme') || theme; } catch {}
  document.documentElement.dataset.theme = theme;
  document.addEventListener('click', event => {
    if (!event.target.closest('[data-theme]') || !event.target.closest('button[data-theme]')) return;
    const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem('talentlens-theme', next); } catch {}
  });
})();
