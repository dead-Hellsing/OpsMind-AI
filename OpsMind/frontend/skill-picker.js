const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const levels = ['Basic', 'Developing', 'Proficient', 'Advanced', 'Expert'];

export function installSkillPicker(root, {skills = {}, catalog = [], legend, help, levelLabel}) {
  const names = [...new Set([...catalog.map(item => item.name), ...Object.keys(skills)])]
    .sort((a, b) => a.localeCompare(b));
  root.innerHTML = `<fieldset class="skill-picker">
    <legend>${esc(legend)}</legend>
    <p class="task-field-help">${esc(help)}</p>
    <div data-skill-rows></div>
    <button type="button" class="button secondary" data-add-skill>Add skill</button>
  </fieldset>`;
  const rows = root.querySelector('[data-skill-rows]');
  const addButton = root.querySelector('[data-add-skill]');
  const error = root.closest('form').querySelector('#form-error');
  const clearError = () => { if (error) error.textContent = ''; };
  root.addEventListener('change', clearError);
  root.addEventListener('input', clearError);

  let rowNumber = 0;
  function addRow(name = '', level = 3, focus = false) {
    const number = ++rowNumber;
    const row = document.createElement('div');
    row.className = 'skill-row';
    const skillOptions = names.map(skill => `<option value="${esc(skill)}" ${skill === name ? 'selected' : ''}>${esc(skill)}</option>`).join('');
    const levelOptions = levels.map((label, index) => {
      const value = index + 1;
      return `<option value="${value}" ${value === Number(level) ? 'selected' : ''}>${value} — ${label}</option>`;
    }).join('');
    row.innerHTML = `
      <label class="field">Skill
        <select data-skill-name aria-label="Skill ${number}" required>
          <option value="">Choose a skill</option>${skillOptions}
          <option value="__new_skill__" data-custom-skill>Add a new skill…</option>
        </select>
      </label>
      <label class="field">${esc(levelLabel)}
        <select data-skill-level aria-label="${esc(levelLabel)} ${number}">${levelOptions}</select>
      </label>
      <button type="button" class="button secondary" data-remove-skill aria-label="Remove skill ${number}">Remove</button>
      <label class="field new-skill-name" hidden>New skill name
        <input data-new-skill aria-label="New skill name ${number}" maxlength="200" placeholder="e.g. JavaScript" disabled>
      </label>`;
    const select = row.querySelector('[data-skill-name]');
    const input = row.querySelector('[data-new-skill]');
    select.addEventListener('change', () => {
      const custom = !!select.selectedOptions[0]?.hasAttribute('data-custom-skill');
      input.disabled = !custom;
      input.required = custom;
      input.closest('label').hidden = !custom;
      if (custom) input.focus();
    });
    row.querySelector('[data-remove-skill]').addEventListener('click', () => {
      row.remove();
      clearError();
      addButton.focus();
    });
    rows.append(row);
    if (focus) select.focus();
  }

  for (const [name, level] of Object.entries(skills)) addRow(name, level);
  addButton.addEventListener('click', () => addRow('', 3, true));
}

export function readSkills(root) {
  const skills = Object.create(null);
  const seen = new Set();
  for (const row of root.querySelectorAll('.skill-row')) {
    const selected = row.querySelector('[data-skill-name]').selectedOptions[0];
    const custom = selected?.hasAttribute('data-custom-skill');
    const name = (custom ? row.querySelector('[data-new-skill]').value : selected?.value || '').trim();
    if (!name) throw new Error('Choose a skill or remove its empty row.');
    const normalized = name.toLowerCase();
    if (seen.has(normalized)) throw new Error(`Choose each skill once. ${name} is already selected.`);
    seen.add(normalized);
    skills[name] = Number(row.querySelector('[data-skill-level]').value);
  }
  return skills;
}
