"""Appearance, persistence and mobile navigation acceptance checks."""
import os
from pathlib import Path

from playwright.sync_api import sync_playwright, expect
from tests.test_web_browser import web_server


def test_appearance_preferences_and_navigation(web_server):
    executable = next((path for path in [Path(os.environ.get("OPSMIND_BROWSER", "")),
                        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
                        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")]
                        if path.is_file()), None)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, **({"executable_path": str(executable)} if executable else {}))
        context = browser.new_context(color_scheme="light", viewport={"width": 1440, "height": 1000})
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
        page.goto(web_server)
        expect(page.get_by_role("heading", name="Operations overview")).to_be_visible()
        expect(page.locator("html")).to_have_attribute("data-theme", "light")
        page.get_by_role("button", name="Switch to dark mode", exact=True).click()
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        page.reload()
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")

        page.locator('nav [data-page="settings"]').click()
        expect(page.get_by_role("heading", name="Make this workspace yours")).to_be_visible()
        expect(page.locator('input[name="display-theme"][value="dark"]')).to_be_checked()
        page.get_by_label("Content spacing").select_option("compact")
        page.get_by_role("switch", name="Reduce motion").check()
        page.get_by_role("combobox", name="Start page", exact=True).select_option("tasks")
        page.reload()
        expect(page.locator("html")).to_have_attribute("data-density", "compact")
        expect(page.locator("html")).to_have_attribute("data-reduce-motion", "true")
        expect(page.get_by_role("switch", name="Reduce motion")).to_be_checked()
        expect(page.get_by_role("combobox", name="Start page", exact=True)).to_have_value("tasks")

        page.goto(web_server)
        expect(page.locator("main h1")).to_have_text("Tasks")
        page.goto(web_server + "/#settings")
        expect(page.locator("main h1")).to_have_text("Settings")
        page.locator('input[name="display-theme"][value="auto"]').check()
        expect(page.locator("html")).to_have_attribute("data-theme", "light")
        page.emulate_media(color_scheme="dark")
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        page.get_by_role("button", name="Reset display preferences").click()
        expect(page.get_by_role("combobox", name="Start page", exact=True)).to_have_value("overview")
        expect(page.locator("html")).to_have_attribute("data-density", "comfortable")

        page.set_viewport_size({"width": 390, "height": 844})
        expect(page.locator("main h1")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.get_by_role("button", name="Toggle navigation").click()
        expect(page.get_by_role("button", name="Toggle navigation")).to_have_attribute("aria-expanded", "true")
        page.locator("#navigation-backdrop").click(position={"x": 350, "y": 300})
        expect(page.get_by_role("button", name="Toggle navigation")).to_have_attribute("aria-expanded", "false")
        assert not errors, errors
        browser.close()
