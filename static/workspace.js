(() => {
  const $ = s => document.querySelector(s);
  const role = $('#account-role'), invite = $('#invite-label');
  if (role && invite) {
    const update = () => { invite.hidden = role.value !== 'recruiter'; };
    role.addEventListener('change', update);
    update();
  }
  const menu = $('.menu'), sidebar = $('#sidebar');
  if (menu && sidebar) {
    function toggle(open) {
      sidebar.classList.toggle('open', open);
      menu.setAttribute('aria-expanded', String(open));
    }
    menu.addEventListener('click', () => toggle(!sidebar.classList.contains('open')));
    document.addEventListener('keydown', e => { if (e.key === 'Escape') toggle(false); });
    document.addEventListener('click', e => { if (!menu.contains(e.target) && !sidebar.contains(e.target)) toggle(false); });
  }
  const skills = $('#required-skills');
  if (skills) document.addEventListener('click', e => {
    const b = e.target.closest('[data-skill]');
    if (!b) return;
    const terms = skills.value.split(/[,;\n]/).map(x => x.trim()).filter(Boolean);
    if (!terms.some(s => s.toLowerCase() === b.dataset.skill)) terms.push(b.dataset.skill);
    skills.value = terms.join(', ');
  });
  const input = $('#resumes'), drop = $('#dropzone'), chosen = $('#chosen');
  if (!input || !drop || !chosen || typeof DataTransfer === 'undefined') return;
  let files = [];
  function sync() {
    const transfer = new DataTransfer();
    chosen.replaceChildren();
    files.forEach((file, index) => {
      transfer.items.add(file);
      const row = document.createElement('div'), label = document.createElement('span'), remove = document.createElement('button');
      row.className = 'pair file-row';
      label.textContent = file.name + ' (' + Math.ceil(file.size / 1024) + ' KiB)';
      remove.type = 'button'; remove.className = 'subtle'; remove.textContent = 'Remove';
      remove.setAttribute('aria-label', 'Remove ' + file.name);
      remove.addEventListener('click', () => { files.splice(index, 1); sync(); });
      row.append(label, remove); chosen.append(row);
    });
    input.files = transfer.files;
  }
  function add(list) {
    for (const file of Array.from(list)) {
      if (!/\.(pdf|docx)$/i.test(file.name) || !file.size || file.size > 4*1024*1024) {
        window.alert('Choose a nonempty PDF or DOCX up to 4 MiB: ' + file.name); continue;
      }
      if (files.includes(file)) continue;
      if (files.length >= 10 || files.reduce((n, x) => n + x.size, file.size) >= 16*1024*1024) {
        window.alert('Use a smaller batch, up to ten files and below 16 MiB.'); break;
      }
      files.push(file);
    }
    sync();
  }
  input.addEventListener('change', () => add(input.files));
  ['dragenter','dragover','dragleave','drop'].forEach(name => drop.addEventListener(name, e => {
    e.preventDefault(); drop.classList.toggle('drag', name === 'dragenter' || name === 'dragover');
    if (name === 'drop') add(e.dataTransfer.files);
  }));
})();
