"""Real-browser acceptance tests, using an isolated database and local Chrome."""
import os
from datetime import date, timedelta
from pathlib import Path
import socket
import subprocess
import sys
import time

import httpx
import pytest
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def web_server(tmp_path):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {**os.environ, "DATABASE_PATH": str(tmp_path / "browser.db")}
    process = subprocess.Popen([sys.executable, "-m", "uvicorn", "web_api:app", "--host", "127.0.0.1", "--port", str(port)],
                               cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            try:
                if httpx.get(url + "/api/workspace").status_code == 200:
                    break
            except httpx.TransportError:
                pass
            time.sleep(.1)
        else:
            pytest.fail("Local test server did not start.")
        yield url
    finally:
        process.terminate()
        process.wait(timeout=10)


def test_manager_journey_and_responsive_pages(web_server):
    with httpx.Client(base_url=web_server, headers={"X-OpsMind-Client":"workspace"}) as client:
        seeded = client.post('/api/employees', json={
            'name':'Skill catalog example', 'role':'Engineer', 'skills':{'Python':3}, 'status':'Inactive',
        })
        assert seeded.status_code == 201

    executable = next((p for p in [Path(os.environ.get("OPSMIND_BROWSER", "")),
                       Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
                       Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")]
                       if p.is_file()), None)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, **({"executable_path": str(executable)} if executable else {}))
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
        page.goto(web_server)
        expect(page.get_by_role("heading", name="Operations overview")).to_be_visible()

        page.locator('nav [data-page="employees"]').click()
        page.get_by_role("button", name="＋ Add employee").click()
        page.get_by_label("Full name").fill("Sara Engineer")
        page.get_by_label("Role", exact=True).fill("Backend engineer")
        page.get_by_role("button", name="Add skill", exact=True).click()
        page.get_by_label("Skill 1", exact=True).select_option("Python")
        page.get_by_label("Proficiency level 1", exact=True).select_option("4")
        page.get_by_role("button", name="Add skill", exact=True).click()
        page.get_by_label("Skill 2", exact=True).select_option("__new_skill__")
        page.get_by_label("New skill name 2", exact=True).fill("SQL")
        page.get_by_label("Proficiency level 2", exact=True).select_option("4")
        page.get_by_role("button", name="Save changes").click()
        expect(page.get_by_role("heading", name="Sara Engineer")).to_be_visible()
        employee_card = page.locator('main article').filter(has=page.get_by_role("heading", name="Sara Engineer"))
        expect(employee_card).to_contain_text("Python · 4/5")
        expect(employee_card).to_contain_text("SQL · 4/5")
        employee_card.get_by_role("button", name="Edit profile").click()
        expect(page.get_by_label("Skill 1", exact=True)).to_have_value("Python")
        expect(page.get_by_label("Skill 2", exact=True)).to_have_value("SQL")
        page.get_by_label("Proficiency level 2", exact=True).select_option("3")
        page.get_by_role("button", name="Save changes").click()
        expect(employee_card).to_contain_text("SQL · 3/5")

        page.locator('nav [data-page="projects"]').click()
        page.get_by_role("button", name="＋ New project").click()
        page.get_by_label("Project name").fill("Customer platform")
        page.get_by_label("Description", exact=True).fill("A platform for customer operations")
        page.get_by_role("button", name="Save changes").click()
        expect(page.get_by_role("heading", name="Customer platform")).to_be_visible()
        page.get_by_role("button", name="Add task", exact=True).click()
        page.get_by_label("Task title").fill("Build customer API")
        page.get_by_label("Deadline", exact=True).fill((date.today() + timedelta(days=10)).isoformat())
        page.get_by_text("Additional details", exact=False).click()
        page.get_by_role("button", name="Add skill", exact=True).click()
        page.get_by_label("Skill 1", exact=True).select_option("Python")
        page.get_by_label("Minimum level 1", exact=True).select_option("3")
        page.get_by_role("button", name="Save changes").click()
        expect(page.locator('#dialog')).not_to_be_visible()

        page.locator('nav [data-page="tasks"]').click()
        expect(page.get_by_role("button", name="Build customer API", exact=True)).to_be_visible()
        page.get_by_role("button", name="Edit", exact=True).click()
        page.get_by_label("Task title").fill("Customer API v2")
        page.get_by_role("button", name="Save changes").click()
        expect(page.get_by_role("button", name="Customer API v2", exact=True)).to_be_visible()
        page.get_by_label("Search tasks").fill("does not exist")
        expect(page.get_by_text("No tasks here yet")).to_be_visible()
        page.get_by_label("Search tasks").fill("")
        page.get_by_role("button", name="Plan", exact=True).click()
        expect(page.get_by_role("status")).to_contain_text("Recommendation is ready", timeout=30000)

        page.locator('nav [data-page="approvals"]').click()
        expect(page.get_by_role("heading", name="Customer API v2")).to_be_visible()
        page.get_by_label("Manager note for recommendation 1").fill("Approved for this sprint")
        page.get_by_role("button", name="✓ Approve & execute").click()
        expect(page.get_by_text("Reviewed", exact=False)).to_contain_text("Approved for this sprint")

        page.locator('nav [data-page="tasks"]').click()
        page.get_by_role("button", name="Update", exact=True).click()
        page.get_by_label("Completion (%)").fill("100")
        page.get_by_label("Progress note or blocker").fill("API delivered")
        page.get_by_role("button", name="Save changes").click()
        expect(page.locator('td .badge.green')).to_have_text("Completed")
        page.get_by_role("button", name="Customer API v2", exact=True).click()
        expect(page.get_by_text("API delivered", exact=False)).to_be_visible()
        page.get_by_role("button", name="Done", exact=True).click()
        with page.expect_download() as info:
            page.get_by_role("button", name="Export CSV").click()
        assert info.value.suggested_filename == "opsmind-tasks.csv"

        for name in ["overview", "projects", "tasks", "employees", "operations", "approvals", "reports", "settings"]:
            page.locator(f'nav [data-page="{name}"]').click()
            expect(page.locator('main h1')).to_be_visible()
        expect(page.get_by_text("Diagnosis credentials", exact=True)).to_be_visible()
        page.set_viewport_size({"width": 390, "height": 844})
        for name in ["overview", "projects", "tasks", "employees", "operations", "approvals", "reports", "settings"]:
            page.locator('#menu').click()
            page.locator(f'nav [data-page="{name}"]').click()
            expect(page.locator('main h1')).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), name
        assert not errors, errors
        browser.close()
