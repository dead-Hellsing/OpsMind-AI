"""Manager guidance: basic task creation through persisted assignment, on a disposable DB."""
import os
from datetime import date, timedelta
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright, expect
from tests.test_web_browser import web_server


def test_guided_task_recommendation_and_assignment(web_server):
    today = date.today()
    deadline = (today + timedelta(days=10)).isoformat()
    with httpx.Client(base_url=web_server, headers={"X-OpsMind-Client": "workspace"}) as client:
        employee = client.post('/api/employees', json={"name": "Sara Manager Test", "role": "Engineer", "skills": {"Python": 4}})
        assert employee.status_code == 201, employee.text
        project = client.post('/api/projects', json={"name": "Manager journey", "start": today.isoformat(), "end": deadline})
        assert project.status_code == 201, project.text
        executable = next((path for path in [Path(os.environ.get('OPSMIND_BROWSER', '')),
            Path(r'C:\Program Files\Google\Chrome\Application\chrome.exe'),
            Path(r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe')] if path.is_file()), None)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, **({"executable_path": str(executable)} if executable else {}))
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
            page.goto(web_server)
            expect(page.get_by_role('heading', name='What needs to get done next?')).to_be_visible()
            page.locator('.setup-guide-action').get_by_role('button', name='Add task', exact=True).click()
            expect(page.get_by_label('Task title', exact=True)).to_be_visible()
            expect(page.get_by_label('Project', exact=True)).to_be_visible()
            expect(page.get_by_label('Deadline', exact=True)).to_be_visible()
            expect(page.get_by_role('button', name='Add skill', exact=True)).not_to_be_visible()
            page.get_by_label('Task title', exact=True).fill('Deliver manager dashboard')
            page.get_by_label('Deadline', exact=True).fill(deadline)
            page.screenshot(path='.test-runs/manager-preview/task-form.png', full_page=True)
            page.get_by_role('button', name='Save changes', exact=True).click()
            expect(page.locator('#dialog')).not_to_be_visible()
            expect(page.get_by_role('heading', name='Add the skills needed for a recommendation')).to_be_visible()
            page.screenshot(path='.test-runs/manager-preview/next-step.png', full_page=True)
            task = next(t for t in client.get('/api/workspace').json()['tasks'] if t['title'] == 'Deliver manager dashboard')
            assert task['assigned_to'] is None
            page.locator('.setup-guide-action').get_by_role('button', name='Add skills for recommendation', exact=True).click()
            expect(page.get_by_role('button', name='Add skill', exact=True)).to_be_visible()
            page.get_by_role('button', name='Add skill', exact=True).click()
            page.get_by_label('Skill 1', exact=True).select_option('Python')
            page.get_by_label('Minimum level 1', exact=True).select_option('3')
            page.get_by_role('button', name='Save changes', exact=True).click()
            expect(page.locator('#dialog')).not_to_be_visible()
            page.locator('.setup-guide-action').get_by_role('button', name='Request employee recommendation', exact=True).click()
            expect(page.locator('main h1')).to_have_text('Approval center', timeout=30000)
            expect(page.get_by_role('heading', name='Why this suggestion?')).to_be_visible()
            expect(page.locator('.rec .reason')).not_to_be_empty()
            expect(page.locator('.rec .action-detail')).to_contain_text('Sara Manager Test')
            assert next(t for t in client.get('/api/workspace').json()['tasks'] if t['id'] == task['id'])['assigned_to'] is None
            page.get_by_role('button', name='✓ Approve & execute').click()
            expect(page.locator('.assignment-confirmation')).to_contain_text('Sara Manager Test is now assigned to Deliver manager dashboard')
            page.screenshot(path='.test-runs/manager-preview/assignment-confirmed.png', full_page=True)
            page.get_by_role('button', name='View assigned task').click()
            expect(page.get_by_role('heading', name='Assigned employee', exact=True)).to_be_visible()
            expect(page.locator('#form-fields')).to_contain_text('Sara Manager Test')
            page.get_by_role('button', name='Done', exact=True).click()
            page.locator('nav [data-page="tasks"]').click()
            expect(page.locator('tbody tr').filter(has_text='Deliver manager dashboard')).to_contain_text('Sara Manager Test')
            page.reload()
            expect(page.locator('tbody tr').filter(has_text='Deliver manager dashboard')).to_contain_text('Sara Manager Test')
            workspace = client.get('/api/workspace').json()
            assigned = next(t for t in workspace['tasks'] if t['id'] == task['id'])
            assert assigned['assigned_to'] == employee.json()['id']
            assert len(workspace['activity']) == 1
            page.goto(web_server + '/#overview')
            page.get_by_role('button', name='Hide guide', exact=True).click()
            expect(page.get_by_role('button', name='Show next step', exact=True)).to_be_visible()
            page.reload()
            expect(page.get_by_role('button', name='Show next step', exact=True)).to_be_visible()
            page.get_by_role('button', name='Show next step', exact=True).click()
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.locator('.setup-guide-action').get_by_role('button', name='Add task', exact=True).click()
            page.get_by_text('Additional details', exact=False).click()
            expect(page.get_by_role('button', name='Add skill', exact=True)).to_be_visible()
            page.get_by_label('Task title', exact=True).fill('Needs unavailable specialist')
            page.get_by_label('Deadline', exact=True).fill(deadline)
            page.get_by_role('button', name='Add skill', exact=True).click()
            page.get_by_label('Skill 1', exact=True).select_option('__new_skill__')
            page.get_by_label('New skill name 1', exact=True).fill('Rust')
            page.get_by_label('Minimum level 1', exact=True).select_option('5')
            page.screenshot(path='.test-runs/manager-preview/task-form-mobile.png', full_page=True)
            page.get_by_role('button', name='Save changes', exact=True).click()
            expect(page.locator('#dialog')).not_to_be_visible()
            page.locator('.setup-guide-action').get_by_role('button', name='Request employee recommendation', exact=True).click()
            expect(page.get_by_role('heading', name='No employee recommendation yet')).to_be_visible()
            expect(page.locator('#form-fields')).to_contain_text('Review employee skills')
            assert len(client.get('/api/workspace').json()['recommendations']) == 1
            assert not errors, errors
            browser.close()


def test_skill_choices_and_project_prerequisites(web_server):
    today = date.today().isoformat()
    deadline = (date.today() + timedelta(days=10)).isoformat()
    with httpx.Client(base_url=web_server, headers={'X-OpsMind-Client': 'workspace'}) as client:
        assert client.post('/api/employees', json={'name':'Picker employee','role':'Engineer','skills':{'Python':4,'SQL':3}}).status_code == 201
        projects = [client.post('/api/projects',json={'name':name,'start':today,'end':deadline}).json()['id'] for name in ['Website','Other project']]
        def create_task(title, project):
            response = client.post('/api/tasks',json={'project_id':project,'title':title,'hours':2,'start':today,'deadline':deadline})
            assert response.status_code == 201, response.text
            return response.json()['id']
        first = create_task('Website API',projects[0])
        second = create_task('Website design',projects[0])
        foreign = create_task('Other project task',projects[1])
        executable = next((p for p in [Path(r'C:\Program Files\Google\Chrome\Application\chrome.exe'),Path(r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe')] if p.is_file()), None)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, **({'executable_path':str(executable)} if executable else {}))
            page = browser.new_page(viewport={'width':1440,'height':1000})
            page.goto(web_server + '/#tasks')
            page.get_by_role('button',name='＋ Create task',exact=True).click()
            page.get_by_label('Task title',exact=True).fill('Chosen dependencies')
            page.get_by_label('Deadline',exact=True).fill(deadline)
            page.get_by_text('Additional details',exact=False).click()
            toggle = page.get_by_label('Yes, it needs to wait for other tasks',exact=True)
            expect(toggle).not_to_be_checked()
            toggle.check()
            expect(page.get_by_label('Website API',exact=True)).to_be_visible()
            expect(page.get_by_label('Other project task',exact=True)).to_have_count(0)
            page.get_by_label('Website API',exact=True).check()
            page.get_by_label('Website design',exact=True).check()
            page.get_by_label('Project',exact=True).select_option(str(projects[1]))
            expect(toggle).not_to_be_checked()
            expect(page.get_by_text('Project changed. Previous prerequisite selections were cleared.',exact=True)).to_be_visible()
            toggle.check()
            expect(page.get_by_label('Website API',exact=True)).to_have_count(0)
            page.get_by_label('Other project task',exact=True).check()
            page.get_by_role('button',name='Add skill',exact=True).click()
            page.get_by_label('Skill 1',exact=True).select_option('Python')
            page.get_by_label('Minimum level 1',exact=True).select_option('4')
            page.get_by_role('button',name='Add skill',exact=True).click()
            page.get_by_label('Skill 2',exact=True).select_option('Python')
            page.get_by_role('button',name='Save changes',exact=True).click()
            expect(page.locator('#form-error')).to_contain_text('Choose each skill once')
            page.get_by_role('button',name='Remove skill 2',exact=True).click()
            expect(page.locator('#form-error')).to_be_empty()
            page.screenshot(path='.test-runs/manager-preview/skill-picker.png',full_page=True)
            page.get_by_role('button',name='Save changes',exact=True).click()
            expect(page.locator('#dialog')).not_to_be_visible()
            task = next(t for t in client.get('/api/workspace').json()['tasks'] if t['title']=='Chosen dependencies')
            context = client.get(f"/api/tasks/{task['id']}").json()
            assert context['task']['required_skills'] == {'Python':4}
            assert [d['dependency_task_id'] for d in context['dependencies']] == [foreign]
            page.goto(web_server + '/#tasks')
            page.locator('tbody tr').filter(has_text='Chosen dependencies').get_by_role('button',name='Edit',exact=True).click()
            page.get_by_text('Additional details',exact=False).click()
            expect(page.get_by_label('Skill 1',exact=True)).to_have_value('Python')
            expect(page.get_by_label('Minimum level 1',exact=True)).to_have_value('4')
            expect(page.locator('#task-prerequisites')).to_contain_text('Other project task')
            page.get_by_role('button',name='Save changes',exact=True).click()
            expect(page.locator('#dialog')).not_to_be_visible()
            assert [d['dependency_task_id'] for d in client.get(f"/api/tasks/{task['id']}").json()['dependencies']] == [foreign]
            page.goto(web_server + '/#tasks')
            page.get_by_role('button',name='＋ Create task',exact=True).click()
            page.get_by_label('Task title',exact=True).fill('Can start independently')
            page.get_by_label('Deadline',exact=True).fill(deadline)
            page.get_by_text('Additional details',exact=False).click()
            toggle.check()
            page.get_by_label('Website API',exact=True).check()
            toggle.uncheck()
            page.get_by_role('button',name='Save changes',exact=True).click()
            expect(page.locator('#dialog')).not_to_be_visible()
            task = next(t for t in client.get('/api/workspace').json()['tasks'] if t['title']=='Can start independently')
            assert client.get(f"/api/tasks/{task['id']}").json()['dependencies'] == []
            browser.close()
