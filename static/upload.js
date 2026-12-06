(() => {
  const fileInput = document.getElementById('resumes');
  const selectedFiles = document.getElementById('selected-files');
  const uploadZone = document.getElementById('upload-zone');
  const chosenFiles = [];

  const readableSize = (size) => {
    if (size < 1024) return `${size} B`;
    if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
    return `${(size / (1024 * 1024)).toFixed(2)} MB`;
  };

  const renderFiles = () => {
    if (!selectedFiles) return;
    selectedFiles.replaceChildren();
    if (!chosenFiles.length) {
      const empty = document.createElement('span');
      empty.className = 'file-empty';
      empty.textContent = 'No files selected yet';
      selectedFiles.appendChild(empty);
      return;
    }
    chosenFiles.forEach((file, index) => {
      const row = document.createElement('div');
      row.className = 'file-item';
      const type = document.createElement('span');
      type.className = 'file-type';
      type.textContent = file.name.toLowerCase().endsWith('.pdf') ? 'PDF' : 'DOCX';
      const meta = document.createElement('div');
      meta.className = 'file-meta';
      const name = document.createElement('strong');
      name.textContent = file.name;
      const size = document.createElement('small');
      size.textContent = readableSize(file.size);
      meta.append(name, size);
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'file-remove';
      remove.setAttribute('aria-label', `Remove ${file.name}`);
      remove.textContent = '×';
      remove.addEventListener('click', () => {
        chosenFiles.splice(index, 1);
        syncInputFiles();
        renderFiles();
      });
      row.append(type, meta, remove);
      selectedFiles.appendChild(row);
    });
  };

  const syncInputFiles = () => {
    if (!fileInput) return;
    const transfer = new DataTransfer();
    chosenFiles.forEach((file) => transfer.items.add(file));
    fileInput.files = transfer.files;
  };

  const addFiles = (fileList) => {
    const incoming = Array.from(fileList || []);
    for (const file of incoming) {
      if (!/\.(pdf|docx)$/i.test(file.name)) {
        window.alert(`${file.name}: please choose a PDF or DOCX file.`);
        continue;
      }
      if (file.size > 4 * 1024 * 1024) {
        window.alert(file.name + ': choose a file up to 4 MiB.');
        continue;
      }
      if (chosenFiles.includes(file)) continue;
      if (chosenFiles.length === 10) {
        window.alert('Select up to ten resumes per batch.');
        break;
      }
      const existingSize = chosenFiles.reduce((sum, current) => sum + current.size, 0);
      if (existingSize + file.size >= 16 * 1024 * 1024) {
        window.alert('The batch exceeds the 16 MiB request limit. Remove a file or use another batch.');
        continue;
      }
      chosenFiles.push(file);
    }
    syncInputFiles();
    renderFiles();
  };

  if (fileInput) {
    fileInput.addEventListener('change', () => {
      addFiles(fileInput.files);
    });
  }

  if (uploadZone) {
    ['dragenter', 'dragover'].forEach((eventName) => uploadZone.addEventListener(eventName, (event) => {
      event.preventDefault();
      uploadZone.classList.add('dragover');
    }));
    ['dragleave', 'drop'].forEach((eventName) => uploadZone.addEventListener(eventName, (event) => {
      event.preventDefault();
      uploadZone.classList.remove('dragover');
    }));
    uploadZone.addEventListener('drop', (event) => addFiles(event.dataTransfer.files));
  }

})();
