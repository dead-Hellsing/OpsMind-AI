/* Persistent display preferences and accessible navigation enhancements. */
(() => {
  'use strict';
  const key = 'opsmind.preferences';
  const defaults = { theme: 'auto', density: 'comfortable', reduceMotion: false, startPage: 'overview' };
  const pageNames = { overview: 'Overview', projects: 'Projects', tasks: 'Tasks', employees: 'Team members', operations: 'AI Operations', approvals: 'Approval center', followups: 'Solution follow-up', reports: 'Reports & activity', settings: 'Settings' };
  const $ = (selector, parent = document) => parent.querySelector(selector);
  const systemTheme = matchMedia('(prefers-color-scheme: dark)');
  let preferences = read();
  let toastTimer;
  const selection = new Map();

  function normalize(value) {
    if (!value || typeof value !== 'object') value = {};
    return {
      theme: ['light', 'dark', 'auto'].includes(value.theme) ? value.theme : defaults.theme,
      density: ['comfortable', 'compact'].includes(value.density) ? value.density : defaults.density,
      reduceMotion: value.reduceMotion === true,
      startPage: Object.hasOwn(pageNames, value.startPage) ? value.startPage : defaults.startPage,
    };
  }
  function read() {
    try { return normalize(JSON.parse(localStorage.getItem(key) || '{}')); }
    catch { return { ...defaults }; }
  }
  function notify(message) {
    const toast = $('#toast');
    if (!toast) return;
    toast.textContent = message;
    toast.classList.add('visible');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.remove('visible'), 4000);
  }
  function save() {
    let stored = true;
    try { localStorage.setItem(key, JSON.stringify(preferences)); }
    catch { stored = false; }
    apply();
    notify(stored ? 'Display preferences saved for this browser.' : 'Preferences applied for this visit. Browser storage is unavailable.');
  }
  function apply() {
    const dark = preferences.theme === 'dark' || (preferences.theme === 'auto' && systemTheme.matches);
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    document.documentElement.dataset.density = preferences.density;
    document.documentElement.dataset.reduceMotion = String(preferences.reduceMotion);
    const meta = $('meta[name="theme-color"]');
    if (meta) meta.content = dark ? '#0b1422' : '#f3f6fb';
    const toggle = $('#appearance-toggle');
    if (toggle) {
      toggle.setAttribute('aria-label', dark ? 'Switch to light mode' : 'Switch to dark mode');
      toggle.setAttribute('title', dark ? 'Switch to light mode' : 'Switch to dark mode');
      toggle.setAttribute('aria-pressed', String(dark));
      toggle.innerHTML = dark
        ? '<svg aria-hidden="true" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/></svg>'
        : '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="M20.5 14a8.5 8.5 0 0 1-10.5-10.5A8.5 8.5 0 1 0 20.5 14Z"/></svg>';
    }
    document.querySelectorAll('input[name="display-theme"]').forEach(input => { input.checked = input.value === preferences.theme; });
    if ($('#display-density')) $('#display-density').value = preferences.density;
    if ($('#display-motion')) $('#display-motion').checked = preferences.reduceMotion;
    if ($('#display-start')) $('#display-start').value = preferences.startPage;
  }

  function mountSettings(main) {
    if (location.hash !== '#settings' || $('#display-settings', main)) return;
    const section = document.createElement('section');
    section.id = 'display-settings';
    section.className = 'panel display-settings';
    section.setAttribute('aria-labelledby', 'display-settings-title');
    section.innerHTML = `
      <div class="panel-header"><div><h2 id="display-settings-title">Make this workspace yours</h2><p>Changes apply immediately and are saved in this browser.</p></div><span class="settings-local-label">Display preferences</span></div>
      <div class="panel-body">
        <fieldset class="theme-choices"><legend>Appearance</legend>
          <label class="theme-choice"><input type="radio" name="display-theme" value="light"><span class="theme-preview preview-light" aria-hidden="true"><i></i><b></b><b></b></span><span class="theme-choice-title">Light</span><small>A bright, clear workspace</small></label>
          <label class="theme-choice"><input type="radio" name="display-theme" value="dark"><span class="theme-preview preview-dark" aria-hidden="true"><i></i><b></b><b></b></span><span class="theme-choice-title">Dark</span><small>Comfortable in low light</small></label>
          <label class="theme-choice"><input type="radio" name="display-theme" value="auto"><span class="theme-preview preview-auto" aria-hidden="true"><i></i><b></b><b></b></span><span class="theme-choice-title">Use device setting</span><small>Follow your system theme</small></label>
        </fieldset>
        <div class="display-settings-grid">
          <div><label class="field" for="display-density">Content spacing<select id="display-density"><option value="comfortable">Comfortable</option><option value="compact">Compact</option></select></label><p class="setting-help">Choose more breathing room or fit more rows on screen.</p></div>
          <div><label class="field" for="display-start">Start page<select id="display-start">${Object.entries(pageNames).map(([value, label]) => `<option value="${value}">${label}</option>`).join('')}</select></label><p class="setting-help">Used when opening OpsMind without a page in the link.</p></div>
        </div>
        <div class="motion-setting"><div><label for="display-motion">Reduce motion</label><p class="setting-help">Limit interface transitions. Your device accessibility preference is also respected.</p></div><input id="display-motion" type="checkbox" role="switch"></div>
        <div class="display-settings-footer"><span>No account or operational data is changed.</span><button type="button" class="button secondary" id="display-reset">Reset display preferences</button></div>
      </div>`;
    const heading = $('.page-heading', main);
    if (heading) heading.after(section); else main.prepend(section);
    section.addEventListener('change', event => {
      const input = event.target;
      if (input.name === 'display-theme') preferences.theme = input.value;
      else if (input.id === 'display-density') preferences.density = input.value;
      else if (input.id === 'display-start') preferences.startPage = input.value;
      else if (input.id === 'display-motion') preferences.reduceMotion = input.checked;
      else return;
      preferences = normalize(preferences);
      save();
    });
    $('#display-reset', section).addEventListener('click', () => { preferences = { ...defaults }; save(); });
    apply();
  }

  const labels = {
    'llm provider': 'Planning model provider', 'openai model': 'OpenAI planning model',
    'gemini model': 'Gemini planning model', 'openai api key': 'OpenAI credentials',
    'gemini api key': 'Gemini planning credentials', 'problem solving model': 'Diagnosis model',
    'problem solving api key': 'Diagnosis credentials', 'diagnosis runtime': 'Diagnosis engine',
    'planning runtime': 'Planning engine', 'workflow runtime': 'Workflow engine', Storage: 'Data storage',
  };
  const headings = {
    overview: ['Operations overview', 'Track delivery, team capacity, and decisions that need your attention.'],
    projects: ['Projects', 'Organize initiatives, deadlines, and the work needed to deliver them.'],
    employees: ['Team & capacity', 'Manage skills and commitments, and review the next five workdays.'],
    operations: ['AI Operations', 'Preview capacity, plan assignments, and investigate tasks at risk.'],
    approvals: ['Approval center', 'Review the evidence and proposed changes before they are applied.'],
    followups: ['Solution follow-up', 'Review new progress after each decision and reassess work that still needs attention.'],
    reports: ['Reports & activity', 'Review delivery, workload, and the execution history.'],
    settings: ['Settings', 'Personalize your workspace and check the connected engines.'],
  };
  function enhancePage(main) {
    const current = location.hash.slice(1) || 'overview';
    const heading = $('.page-heading', main);
    if (heading && !heading.dataset.refined) {
      heading.dataset.refined = 'true';
      const copy = headings[current];
      if (copy) {
        const title = $('h1', heading);
        const description = heading.querySelector('h1 + p');
        if (title) title.textContent = copy[0];
        if (description) description.textContent = copy[1];
      }
    }
    mountSettings(main);
    document.querySelectorAll('#configuration .settings-row').forEach(row => {
      if (row.dataset.refined) return;
      row.dataset.refined = 'true';
      const label = $('span', row);
      const value = $('strong', row);
      if (label && labels[label.textContent]) label.textContent = labels[label.textContent];
      if (value) {
        const text = value.textContent;
        if (text === 'CONFIGURED' || text === 'READY') { value.textContent = text === 'READY' ? 'Ready' : 'Configured'; value.classList.add('connection-ready'); }
        else if (text === 'NOT SET' || text === 'NOT INSTALLED') { value.textContent = text === 'NOT SET' ? 'Not configured' : 'Not installed'; value.classList.add('connection-unset'); }
      }
    });
    for (const id of ['plan-task', 'monitor-task']) {
      const control = document.getElementById(id);
      if (!control || control.dataset.restored) continue;
      control.dataset.restored = 'true';
      const value = selection.get(id);
      if (value && [...control.options].some(option => option.value === value)) control.value = value;
    }
    const menu = $('#menu');
    if (menu) { menu.setAttribute('aria-controls', 'sidebar'); menu.setAttribute('aria-expanded', String(document.body.classList.contains('menu-open'))); }
  }

  function initialize() {
    const topbar = $('.topbar-right');
    if (topbar && !$('#appearance-toggle')) {
      const toggle = document.createElement('button');
      toggle.type = 'button'; toggle.id = 'appearance-toggle'; toggle.className = 'icon-button appearance-toggle';
      toggle.addEventListener('click', () => {
        preferences.theme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
        save();
      });
      topbar.insertBefore(toggle, $('#refresh'));
    }
    const backdrop = document.createElement('button');
    backdrop.id = 'navigation-backdrop'; backdrop.type = 'button'; backdrop.tabIndex = -1;
    backdrop.setAttribute('aria-label', 'Close navigation');
    backdrop.addEventListener('click', () => { document.body.classList.remove('menu-open'); });
    document.body.append(backdrop);
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape') document.body.classList.remove('menu-open');
    });
    document.addEventListener('change', event => {
      if (['plan-task', 'monitor-task'].includes(event.target.id)) selection.set(event.target.id, event.target.value);
    });
    const main = $('#main');
    if (main) {
      new MutationObserver(() => enhancePage(main)).observe(main, { childList: true, subtree: true });
      enhancePage(main);
    }
    new MutationObserver(() => {
      const menu = $('#menu');
      if (menu) menu.setAttribute('aria-expanded', String(document.body.classList.contains('menu-open')));
    }).observe(document.body, { attributes: true, attributeFilter: ['class'] });
    apply();
  }
  systemTheme.addEventListener('change', () => { if (preferences.theme === 'auto') apply(); });
  window.addEventListener('storage', event => { if (event.key === key || event.key === null) { preferences = read(); apply(); } });
  if (!location.hash && preferences.startPage !== 'overview') location.hash = preferences.startPage;
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initialize, { once: true });
  else initialize();
})();
