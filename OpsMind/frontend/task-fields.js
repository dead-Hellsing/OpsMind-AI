const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export function installTaskFields(form, {tasks = [], dependencies = [], editing = false}) {
  const root = form.querySelector('#task-prerequisites');
  if(editing) {
    root.innerHTML = `<fieldset class="task-prerequisite-picker"><legend>Does this task need to wait for another task?</legend><p class="task-field-help">Existing prerequisites cannot be changed after creation.</p>${dependencies.length ? `<ul>${dependencies.map(d=>`<li>${esc(d.title)} · ${esc(d.status)}</li>`).join('')}</ul>` : '<p class="task-field-help">No. This task has no prerequisites.</p>'}</fieldset>`;
    return;
  }
  const project = form.elements.project_id;
  root.innerHTML = `<fieldset class="task-prerequisite-picker"><legend>Does this task need to wait for another task?</legend><p class="task-field-help">Optional. Leave this off if the task can start on its own. Only unfinished tasks from the selected project are listed.</p><label class="task-dependency-option"><input type="checkbox" data-needs-prerequisites aria-controls="task-dependency-list" aria-expanded="false">Yes, it needs to wait for other tasks</label><div id="task-dependency-list" hidden></div><p class="task-field-help" data-dependency-note role="status"></p></fieldset>`;
  const toggle = root.querySelector('[data-needs-prerequisites]');
  const list = root.querySelector('#task-dependency-list');
  function renderOptions() {
    const candidates = tasks.filter(t=>Number(t.project_id)===Number(project.value)&&t.status!=='Completed');
    list.innerHTML = candidates.length ? candidates.map(t=>`<label class="task-dependency-option"><input type="checkbox" name="dependencies" value="${t.id}"><span>${esc(t.title)}</span></label>`).join('') : '<p class="task-field-help">No unfinished tasks in this project. Leave this off if no other work needs to finish first.</p>';
  }
  toggle.addEventListener('change', () => {
    list.hidden = !toggle.checked;
    toggle.setAttribute('aria-expanded',String(toggle.checked));
    if(!toggle.checked) list.querySelectorAll('input').forEach(input=>input.checked=false);
  });
  project.addEventListener('change', () => {
    const hadSelections = !!list.querySelector('input:checked');
    toggle.checked=false;
    list.hidden=true;
    toggle.setAttribute('aria-expanded','false');
    renderOptions();
    root.querySelector('[data-dependency-note]').textContent=hadSelections?'Project changed. Previous prerequisite selections were cleared.':'';
  });
  renderOptions();
}

export function readTaskDependencies(form) {
  return [...form.querySelectorAll('#task-dependency-list input:checked')].map(input=>Number(input.value));
}
