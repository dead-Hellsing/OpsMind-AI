# Appearance and UX update

The web workspace now includes light, dark, and device-controlled appearance. A header toggle switches directly between light and dark; Settings provides all three choices with visual previews. The saved appearance is applied before styles load to reduce a flash of the opposite theme.

Display preferences also include comfortable/compact spacing, reduced motion, and a preferred start page. They are validated and saved to this browser's local storage, update across tabs, and gracefully fall back to visit-only preferences when storage is unavailable. Explicit page links take priority over the start-page preference.

Settings separates display preferences from existing model connection status and uses readable connection labels. Other changes include simpler page headings, clearer focus targets, sticky top navigation, mobile navigation dismissal and a backdrop, and retaining selected planning/monitoring tasks after a result refresh.

The appearance stylesheet covers panels, task tables, statuses, inputs, dialogs, charts, messages and the settings controls. System reduced-motion preferences are respected independently of the saved switch.

## Verification status

Implementation files and browser acceptance coverage were added. This update has **not yet been executed or visually verified**: the command runtime is unavailable and the local server currently refuses connections. Earlier backend and browser test results do not validate this appearance change.

When execution is available:

```powershell
.\.venv\Scripts\python.exe -B -m pip install --no-cache-dir -r requirements-dev.txt
.\.venv\Scripts\python.exe -B -m pytest tests/test_web_browser.py tests/test_appearance_browser.py -q
.\.venv\Scripts\python.exe -B run.py
```

The tests use isolated databases and browser contexts. They cover light/dark persistence, device-theme changes, spacing and motion preferences, start-page behavior, deep links, mobile navigation and console errors. Display preferences do not configure employee permissions, work calendars or provider credentials.
