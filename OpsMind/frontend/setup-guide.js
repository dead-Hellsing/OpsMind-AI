const key = "opsmind.managerGuideHidden";
let hidden = false;
const escape = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

export function renderSetupGuide(state) {
  const { employees = [], projects = [], tasks = [], recommendations = [] } = state;
  const pending = recommendations.filter(item => item.status === "PENDING");
  const available = tasks.filter(item => item.assigned_to == null && item.status === "Pending").sort((a, b) => b.id - a.id);
  const task = available.find(item => !pending.some(rec => rec.task_id === item.id)) || available[0];
  const activeProject = projects.some(item => item.status !== "Completed");
  let title, description, action;
  if (pending.length) {
    title = "Review the suggestions waiting for you";
    description = `${pending.length} suggestion${pending.length === 1 ? '' : 's'} need your decision. Read why the employee was recommended, then approve or reject. No assignment changes before approval.`;
    action = '<button type="button" class="button primary" data-page="approvals">Review suggestions</button>';
  } else if (!employees.some(item => item.status === "Active")) {
    title = "Start by adding someone to your team";
    description = "Add an employee, their skills, and their available hours so OpsMind can suggest who should do the work.";
    action = '<button type="button" class="button primary" data-create="employee">Add employee</button>';
  } else if (!activeProject) {
    title = "Create a project for the work";
    description = "A project groups related tasks. Give it a name and dates, then add your first task.";
    action = '<button type="button" class="button primary" data-create="project">Create project</button>';
  } else if (task) {
    const needsSkills = !task.has_required_skills;
    title = needsSkills ? "Add the skills needed for a recommendation" : "Find the right employee for your task";
    description = needsSkills ? `“${escape(task.title)}” is saved. Add the skills this task needs so OpsMind can match it with an employee.` : `“${escape(task.title)}” is saved and unassigned. Request a recommendation based on skills and available time. You make the final decision.`;
    action = `<button type="button" class="button primary" data-guide-task="${task.id}">${needsSkills ? 'Add skills for recommendation' : 'Request employee recommendation'}</button>`;
  } else {
    title = "What needs to get done next?";
    description = "Add a task with a project and deadline. OpsMind can then suggest an employee for you to review.";
    action = '<button type="button" class="button primary" data-create="task">Add task</button>';
  }
  const assigned = tasks.find(item => item.assigned_to != null && item.status !== "Completed");
  const steps = ["Add a task", "Request a recommendation", "Review the reason & approve", "Confirm the employee on the task"];
  const shortcuts = `<div class="actions manager-shortcuts"><button type="button" class="button secondary" data-create="task">Add task</button>${task ? `<button type="button" class="button secondary" data-guide-task="${task.id}">Request employee recommendation</button>` : ''}<button type="button" class="button secondary" data-page="approvals">Review suggestions${pending.length ? ` (${pending.length})` : ''}</button></div>`;
  if (hidden) return `<section class="setup-guide-shortcut">${shortcuts}<button type="button" class="text-link" data-guide-toggle>Show next step</button></section>`;
  return `<section class="panel setup-guide" aria-labelledby="manager-next-step">
    <div class="setup-guide-header"><div><p class="setup-guide-caption">YOUR NEXT STEP</p><h2 id="manager-next-step">${title}</h2></div><button type="button" class="text-link" data-guide-toggle>Hide guide</button></div>
    <p class="manager-guidance">${description}</p>
    <div class="setup-guide-action">${action}<span class="setup-guide-caption">You approve every assignment.</span></div>
    <ol class="setup-guide-steps">${steps.map((label, index) => `<li class="setup-guide-step"><span class="setup-step-marker" aria-hidden="true">${index + 1}</span><span>${label}</span></li>`).join('')}</ol>
    ${assigned ? `<p class="setup-guide-caption">Assignment confirmed: <button type="button" class="text-link" data-task="${assigned.id}">${escape(assigned.title)}</button> → ${escape(assigned.employee_name || employees.find(item => item.id === assigned.assigned_to)?.name || 'Assigned employee')}.</p>` : ''}
    ${shortcuts}
  </section>`;
}

export function installSetupGuide(render) {
  try { hidden = localStorage.getItem(key) === "true"; } catch {}
  document.addEventListener("click", event => {
    if (event.target.closest("[data-guide-toggle]")) {
      hidden = !hidden;
      try { localStorage.setItem(key, String(hidden)); } catch {}
      render();
      document.querySelector("[data-guide-toggle]")?.focus();
    }
  });
}
