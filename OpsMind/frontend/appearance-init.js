/* Apply the saved appearance before the first paint. */
(() => {
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem('opsmind.preferences') || '{}') || {}; } catch {}
  const choice = ['light', 'dark', 'auto'].includes(saved.theme) ? saved.theme : 'auto';
  const dark = choice === 'dark' || (choice === 'auto' && matchMedia('(prefers-color-scheme: dark)').matches);
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  document.documentElement.dataset.density = saved.density === 'compact' ? 'compact' : 'comfortable';
  document.documentElement.dataset.reduceMotion = saved.reduceMotion === true ? 'true' : 'false';
})();
