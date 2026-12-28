(() => {
  'use strict';

  const MAX_TEXT = 600;
  const MAX_FILE_BYTES = 25 * 1024 * 1024;
  const MAX_FILES = 10;
  const initialized = new WeakSet();

  function init(root) {
    if (initialized.has(root)) return;
    initialized.add(root);

    const workspace = root.querySelector('[data-mk-mark-window]');
    const form = root.querySelector('[data-mk-mark-form]');
    const input = form?.querySelector('textarea[name="intent"], textarea[name="value"]');
    if (!workspace || !form || !input) return;

    const $ = (selector) => root.querySelector(selector);
    const announce = (message, state = 'error') => {
      const feedback = $('[data-mk-mark-feedback]');
      if (feedback) {
        feedback.textContent = message;
        feedback.hidden = !message;
        // A verified intake is not a validation failure.
        feedback.dataset.state = message ? state : '';
      }
    };
    const scope = root.dataset.mkMarkScope || 'unknown';
    const draftKey = 'mk:mark:tab-draft:' + scope;
    const draftScope = scope + ':' + (root.dataset.mkMarkResponsibility || 'all');
    let activeDraftId = null;
    const activeId = 'active:' + draftScope;
    let draftWrites = Promise.resolve();
    let draftBusy = false;
    const intakeUrl = root.dataset.mkMarkIntakeUrl;
    const currentReceiptKey = 'mk:mark:current-receipt:' + draftScope;
    let currentReceiptId = null;
    const receiptPanel = $('[data-mk-mark-receipt]');
    let requestKey = null;
    let requestFingerprint = null;
    let received = false;
    let sending = false;
    let intakeController = null;
    let cancellingIntake = false;
    let offerFallback = false;
    let editRevision = 0;
    let links = [];
    let attachments = [];
    let consent = false;
    let submission = null;
    let previousFocus = null;
    let mode = 'inline';
    let previewUrl = null;
    const hasLocalReferences = () => attachments.length > 0 || links.length > 0;

    // Explicit local drafts use IndexedDB (File objects, not paths or base64).
    // Session storage continues to retain only the current text/link editor.
    function setSaved(saved) {
      const action = $('[data-mk-mark-save]');
      if (!action) return;
      action.title = 'Brouillon';
      action.setAttribute('aria-label', 'Brouillon');
    }

    async function draftStore(mode, operation) {
      if (scope === 'unknown' || !window.indexedDB) throw new Error('Local storage unavailable');
      const db = await new Promise((resolve, reject) => {
        const request = indexedDB.open('makolo-mark-local-drafts', 1);
        request.onupgradeneeded = () => {
          const store = request.result.createObjectStore('drafts', { keyPath: 'id' });
          store.createIndex('scope', 'scope');
        };
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
        request.onblocked = () => reject(new Error('Local storage blocked'));
      });
      try {
        return await new Promise((resolve, reject) => {
          const transaction = db.transaction('drafts', mode);
          const request = operation(transaction.objectStore('drafts'));
          transaction.oncomplete = () => resolve(request.result);
          transaction.onabort = () => reject(transaction.error || new Error('Local storage interrupted'));
          transaction.onerror = () => reject(transaction.error);
        });
      } finally { db.close(); }
    }
    function draftSnapshot(id) {
      return {
        id, scope: draftScope, text: input.value, links: [...links],
        files: [...attachments], fileIds: attachments.map(fileIdentity),
        context: markContext(), requestKey, requestFingerprint,
        updatedAt: Date.now(),
      };
    }
    function queueDraftWrite(operation) {
      const write = draftWrites.catch(() => {}).then(operation);
      draftWrites = write;
      return write;
    }
    function saveActiveDraft() {
      const snapshot = draftSnapshot(activeId);
      snapshot.active = true;
      const populated = Boolean(snapshot.text.trim() || snapshot.links.length || snapshot.files.length);
      return queueDraftWrite(() => draftStore('readwrite', store =>
        populated ? store.put(snapshot) : store.delete(activeId)));
    }
    async function saveCurrentDraft() {
      if (!input.value.trim() && !hasLocalReferences()) return null;
      const id = activeDraftId && activeDraftId !== activeId ? activeDraftId : newRequestKey();
      const snapshot = draftSnapshot(id);
      await queueDraftWrite(() => draftStore('readwrite', store => {
        store.delete(activeId);
        return store.put(snapshot);
      }));
      return id;
    }
    async function takeDraft(draft) {
      const current = input.value.trim() || hasLocalReferences()
        ? draftSnapshot(newRequestKey()) : null;
      // Atomically move the chosen record into the working slot and preserve
      // a different unfinished composition, if present.
      await queueDraftWrite(() => draftStore('readwrite', store => {
        if (current) store.put(current);
        store.delete(draft.id);
        return store.put({ ...draft, id: activeId, active: true });
      }));
      applyDraft({ ...draft, id: activeId, active: true });
    }
    function resetDraftEditor() {
      closePreview();
      closeAssetForm();
      input.value = '';
      links = [];
      attachments = [];
      $('[data-mk-mark-selected]')?.remove();
      requestKey = null;
      requestFingerprint = null;
      activeDraftId = null;
      resetConsent();
      renderReferences();
      try { window.sessionStorage.removeItem(draftKey); } catch (_) {}
      updateComposer();
    }
    function restoreSelection(selected) {
      $('[data-mk-mark-selected]')?.remove();
      if (!selected?.kind || !selected?.id) return;
      const group = document.createElement('div');
      group.className = 'mk-mark-selected';
      group.setAttribute('data-mk-mark-selected', '');
      const label = document.createElement('span');
      label.textContent = 'Élément sélectionné';
      group.append(label);
      for (const key of ['kind', 'id', 'family']) {
        if (typeof selected[key] !== 'string') continue;
        const field = document.createElement('input');
        field.type = 'hidden'; field.name = 'selected_' + key; field.value = selected[key];
        group.append(field);
      }
      const remove = document.createElement('button');
      remove.type = 'button'; remove.className = 'mk-action-button';
      remove.dataset.variant = 'secondary'; remove.textContent = 'Retirer';
      remove.addEventListener('click', () => { group.remove(); resetConsent(); });
      group.append(remove);
      input.after(group);
    }
    function applyDraft(draft) {
      resetDraftEditor();
      activeDraftId = activeId;
      input.value = draft.text || '';
      links = (draft.links || []).filter(isSafeUrl);
      attachments = (draft.files || []).filter(file => file instanceof File);
      attachments.forEach((file, index) => {
        if (draft.fileIds?.[index]) fileIdentities.set(file, draft.fileIds[index]);
      });
      restoreSelection(draft.context?.selected);
      requestKey = draft.requestKey || null;
      requestFingerprint = draft.requestFingerprint || null;
      renderReferences();
      persist();
      updateComposer();
    }
    async function showDrafts() {
      if (sending || draftBusy || (speechPanel && !speechPanel.hidden)) return;
      const dialog = $('[data-mk-mark-drafts]');
      const list = $('[data-mk-mark-draft-list]');
      if (!dialog?.showModal || !list) return;
      draftBusy = true;
      try {
        await draftWrites.catch(() => {});
        const records = (await draftStore('readonly', store => store.index('scope').getAll(draftScope)))
          .filter(draft => !draft.active && draft.id !== activeId);
        list.replaceChildren();
        if (!records.length) {
          const empty = document.createElement('p');
          empty.textContent = 'Aucun brouillon';
          list.append(empty);
        }
        for (const draft of records.sort((x,y) => y.updatedAt - x.updatedAt)) {
          const row = document.createElement('div');
          row.className = 'mk-mark-draft-row';
          const open = document.createElement('button');
          open.type = 'button'; open.className = 'mk-mark-draft-open';
          const title = document.createElement('strong');
          title.textContent = draft.text?.trim().slice(0, 100) || 'Pièces jointes';
          const detail = document.createElement('small');
          detail.textContent = new Date(draft.updatedAt).toLocaleString() +
            (draft.files?.length ? ' · ' + draft.files.length + ' pièce(s)' : '');
          open.append(title, detail);
          open.addEventListener('click', async () => {
            if (draftBusy || sending) return;
            draftBusy = true;
            try {
              await takeDraft(draft);
              dialog.close(); input.focus();
            } catch (_) { announce('Impossible de reprendre ce brouillon.'); dialog.close(); }
            finally { draftBusy = false; }
          });
          const remove = document.createElement('button');
          remove.type = 'button'; remove.className = 'mk-action-button';
          remove.dataset.variant = 'quiet'; remove.textContent = 'Supprimer';
          remove.setAttribute('aria-label', 'Supprimer le brouillon : ' + title.textContent);
          remove.addEventListener('click', async () => {
            if (draftBusy || !window.confirm('Supprimer ce brouillon ?')) return;
            draftBusy = true;
            try {
              await draftStore('readwrite', store => store.delete(draft.id));
              row.remove();
              if (!list.children.length) {
                const empty = document.createElement('p');
                empty.textContent = 'Aucun brouillon'; list.append(empty);
              }
            } catch (_) { announce('Suppression impossible.'); dialog.close(); }
            finally { draftBusy = false; }
          });
          row.append(open, remove); list.append(row);
        }
        if (!dialog.open) dialog.showModal();
      } catch (_) { announce('Impossible d’ouvrir les brouillons sur cet appareil.'); }
      finally { draftBusy = false; }
    }

    function persist() {
      try {
        const snapshot = { text: input.value, links, draftId: activeId, draftScope };
        window.sessionStorage.setItem(draftKey, JSON.stringify(snapshot));
        setSaved(Boolean(input.value.trim() || links.length));
        return true;
      } catch (_) {
        setSaved(false);
        // Browsers without session storage retain the in-memory editor.
        return false;
      }
    }

    function restore() {
      try {
        const raw = window.sessionStorage.getItem(draftKey);
        if (!raw) return;
        const saved = JSON.parse(raw);
        if (!input.value && typeof saved.text === 'string') input.value = saved.text;
        setSaved(Boolean(input.value.trim() || saved.links?.length));
        if (Array.isArray(saved.links)) {
          links = saved.links.filter((url) => typeof url === 'string' && isSafeUrl(url)).slice(0, 8);
        }
      } catch (_) {
        links = [];
      }
    }

    function isSafeUrl(value) {
      if (typeof value !== 'string' || value.length > 2048) return false;
      try {
        const url = new URL(value);
        return ['http:', 'https:'].includes(url.protocol) && !url.username && !url.password && !!url.hostname;
      } catch (_) {
        return false;
      }
    }

    function resetConsent() {
      editRevision += 1;
      received = false;
      offerFallback = false;
      consent = false;
      const panel = $('[data-mk-mark-text-consent]');
      if (panel) panel.hidden = true;
      updateComposer();
    }

    function preserveActiveDraft() {
      if (draftBusy) return;
      activeDraftId = activeId;
      void saveActiveDraft().catch(() => announce('Impossible de conserver la composition sur cet appareil.'));
    }

    function closePreview() {
      const dialog = $('[data-mk-mark-preview]');
      if (dialog?.open) dialog.close();
      const body = $('[data-mk-mark-preview-body]');
      body?.replaceChildren();
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      previewUrl = null;
    }

    function previewFile(file) {
      const dialog = $('[data-mk-mark-preview]');
      const body = $('[data-mk-mark-preview-body]');
      if (!dialog?.showModal || !body) return;
      closePreview();
      const type = file.type || '';
      let visual;
      if (['image/jpeg', 'image/png', 'image/webp', 'image/gif'].includes(type)) {
        visual = document.createElement('img');
        visual.alt = file.name || 'Image locale';
        visual.className = 'mk-mark-preview-media';
      } else if (['audio/mpeg', 'audio/mp4', 'audio/wav', 'audio/webm', 'audio/x-m4a'].includes(type)) {
        visual = document.createElement('audio');
        visual.controls = true;
        visual.className = 'mk-mark-preview-media';
      }
      const description = document.createElement('p');
      description.textContent = file.name || 'Pièce locale';
      body.appendChild(description);
      if (visual) {
        previewUrl = URL.createObjectURL(file);
        visual.src = previewUrl;
        body.appendChild(visual);
      } else {
        const note = document.createElement('p');
        note.textContent = 'Aperçu indisponible pour ce format. Le fichier reste local.';
        body.appendChild(note);
      }
      dialog.showModal();
      $('[data-mk-mark-preview-close]')?.focus();
    }

    function closeAssetForm() {
      const panel = $('[data-mk-mark-owner-panel]');
      const ownerForm = $('[data-mk-mark-owner-form]');
      if (panel) panel.hidden = true;
      ownerForm?.reset();
    }

    function canSaveAsPersonalAsset(file) {
      const name = (file?.name || '').toLowerCase();
      return ['.pdf', '.docx', '.doc', '.txt', '.jpg', '.jpeg', '.png']
        .some((extension) => name.endsWith(extension));
    }

    function openAssetForm(file) {
      const panel = $('[data-mk-mark-owner-panel]');
      const ownerForm = $('[data-mk-mark-owner-form]');
      if (!panel || !ownerForm || !canSaveAsPersonalAsset(file)) return;
      const fileInput = ownerForm.querySelector('input[name="file"][type="file"]');
      if (!fileInput || typeof DataTransfer === 'undefined') {
        announce('Ouvrez Mes documents pour sélectionner ce fichier et le conserver.');
        return;
      }
      try {
        const transfer = new DataTransfer();
        transfer.items.add(file);
        fileInput.files = transfer.files;
      } catch (_) {
        announce('Le navigateur ne permet pas ce transfert local. Utilisez Mes documents.');
        return;
      }
      const title = ownerForm.elements.namedItem('title');
      if (title) title.value = file.name.replace(/\.[^.]+$/, '').slice(0, 220);
      ['kind', 'sensitivity'].forEach((name) => {
        const select = ownerForm.elements.namedItem(name);
        if (!(select instanceof HTMLSelectElement)) return;
        if (!select.querySelector('option[value=""]')) {
          const option = document.createElement('option');
          option.value = '';
          option.textContent = 'Choisir…';
          option.disabled = true;
          select.prepend(option);
        }
        select.value = '';
      });
      panel.hidden = false;
      panel.scrollIntoView({ block: 'nearest', behavior: 'auto' });
      title?.focus();
      announce('Complétez le type et la confidentialité. Rien n’est encore envoyé.');
    }


    const thumbnailUrls = new Map();
    function imageUrl(file) {
      if (!thumbnailUrls.has(file)) thumbnailUrls.set(file, URL.createObjectURL(file));
      return thumbnailUrls.get(file);
    }
    function releaseUnusedThumbnails() {
      for (const [file, url] of thumbnailUrls) {
        if (!attachments.includes(file)) {
          URL.revokeObjectURL(url);
          thumbnailUrls.delete(file);
        }
      }
    }
    function typedLinks() {
      const recognized = new Set();
      const pattern = /https?:\/\/[^\s<>"']+/ig;
      for (const match of input.value.matchAll(pattern)) {
        const url = match[0].replace(/[.,;!?)]*$/, '');
        if (isSafeUrl(url) && !links.includes(url)) recognized.add(url);
      }
      return [...recognized].slice(0, 6);
    }
    function renderReferences() {
      const target = $('[data-mk-mark-references]');
      if (!target) return;
      releaseUnusedThumbnails();
      target.replaceChildren();
      for (const url of [...links, ...typedLinks()]) {
        const chip = document.createElement('span');
        chip.className = 'mk-mark-link-chip';
        chip.title = 'Lien présent dans votre demande';
        const icon = document.createElement('span');
        icon.setAttribute('aria-hidden', 'true');
        icon.textContent = '↗';
        const label = document.createElement('span');
        label.textContent = url;
        chip.append(icon, label);
        if (links.includes(url)) {
          const remove = document.createElement('button');
          remove.type = 'button';
          remove.setAttribute('aria-label', 'Retirer le lien ' + url);
          remove.textContent = '×';
          remove.addEventListener('click', () => {
            links = links.filter((entry) => entry !== url);
            resetConsent();
            renderReferences();
            persist();
          });
          chip.appendChild(remove);
        }
        target.appendChild(chip);
      }
      attachments.forEach((file) => {
        const item = document.createElement('div');
        item.className = 'mk-mark-file-tile';
        const preview = document.createElement('button');
        preview.type = 'button';
        preview.className = 'mk-mark-file-preview';
        preview.setAttribute('aria-label', 'Aperçu de ' + (file.name || 'Pièce'));
        preview.addEventListener('click', () => previewFile(file));
        if (file.type.startsWith('image/')) {
          const thumbnail = document.createElement('img');
          thumbnail.alt = '';
          thumbnail.loading = 'lazy';
          thumbnail.src = imageUrl(file);
          preview.appendChild(thumbnail);
        } else {
          const extension = (file.name.split('.').pop() || 'FILE').toUpperCase().slice(0, 5);
          const symbol = document.createElement('span');
          symbol.className = 'mk-mark-file-type';
          symbol.textContent = extension;
          preview.appendChild(symbol);
        }
        const name = document.createElement('span');
        name.className = 'mk-mark-file-name';
        name.textContent = file.name || 'Pièce';
        item.append(preview, name);
        const remove = document.createElement('button');
        remove.type = 'button';
        remove.className = 'mk-mark-file-remove';
        remove.setAttribute('aria-label', 'Retirer ' + (file.name || 'la pièce'));
        remove.textContent = '×';
        remove.addEventListener('click', () => {
          attachments = attachments.filter((entry) => entry !== file);
          closeAssetForm();
          resetConsent();
          renderReferences();
          preserveActiveDraft();
        });
        item.appendChild(remove);
        if (canSaveAsPersonalAsset(file) && $('[data-mk-mark-owner-panel]')) {
          const save = document.createElement('button');
          save.type = 'button';
          save.className = 'mk-mark-file-save';
          save.textContent = 'Conserver';
          save.addEventListener('click', () => openAssetForm(file));
          item.appendChild(save);
        }
        target.appendChild(item);
      });
      const choice = $('[data-mk-mark-text-consent]');
      if (choice && !consent) choice.hidden = !offerFallback;
    }

    function addFiles(list) {
      if (!list?.length) return;
      const files = Array.from(list);
      if (files.length + attachments.length > MAX_FILES) {
        announce('10 pièces maximum pour une demande.');
        return;
      }
      const docExtensions = /\.(pdf|docx?|txt|jpe?g|png)$/i;
      const supported = /\.(pdf|docx?|txt|jpe?g|png|webp|m4a|mp4|webm|wav|mp3|aac|ogg)$/i;
      if (files.some((file) =>
        !supported.test(file.name) || !file.size ||
        file.size > (docExtensions.test(file.name) ? 12 * 1024 * 1024 : MAX_FILE_BYTES))) {
        announce('Un fichier est vide, trop volumineux ou son format n’est pas accepté.');
        return;
      }
      const total = [...attachments, ...files].reduce((sum, file) => sum + file.size, 0);
      if (total > 60 * 1024 * 1024) {
        announce('La demande contient trop de pièces volumineuses.');
        return;
      }
      attachments.push(...files);
      closeAssetForm();
      resetConsent();
      renderReferences();
      preserveActiveDraft();
      announce('');
    }

    function setMode(next) {
      if (next === 'minimized' || next === 'inline') closePreview();
      if (next === 'minimized' && speechPanel && !speechPanel.hidden) {
        announce('Terminez ou annulez l’enregistrement avant de réduire Mark.');
        return;
      }
      const desktop = window.matchMedia('(min-width: 1200px)').matches;
      mode = desktop ? next : 'inline';
      root.dataset.mkMarkMode = mode;
      const floatBtn = $('[data-mk-mark-float]');
      const minimizeBtn = $('[data-mk-mark-minimize]');
      const inlineBtn = $('[data-mk-mark-inline]');
      const restoreBtn = $('[data-mk-mark-restore]');
      if (floatBtn) floatBtn.hidden = !desktop || mode !== 'inline';
      if (minimizeBtn) minimizeBtn.hidden = mode !== 'floating';
      if (inlineBtn) inlineBtn.hidden = mode !== 'floating';
      if (restoreBtn) restoreBtn.hidden = mode !== 'minimized';
      if (mode === 'minimized') restoreBtn?.focus();
      else if (next === 'inline') previousFocus?.focus();
      else if (next === 'floating') input.focus();
    }

    restore();
    renderReferences();
    setMode('inline');
    $('[data-mk-mark-preview-close]')?.addEventListener('click', closePreview);
    $('[data-mk-mark-owner-cancel]')?.addEventListener('click', closeAssetForm);
    $('[data-mk-mark-preview]')?.addEventListener('close', closePreview);

    const attachOpen = $('[data-mk-mark-attach-open]');
    const attachMenu = $('[data-mk-mark-attach-menu]');
    attachOpen?.addEventListener('click', () => {
      if (!attachMenu) return;
      attachMenu.hidden = !attachMenu.hidden;
      attachOpen.setAttribute('aria-expanded', String(!attachMenu.hidden));
      if (!attachMenu.hidden) attachMenu.querySelector('button')?.focus();
      updateComposer();
    });
    const pickerMap = {
      '[data-mk-mark-photo-open]': '[data-mk-mark-photo]',
      '[data-mk-mark-gallery-open]': '[data-mk-mark-gallery]',
      '[data-mk-mark-files-open]': '[data-mk-mark-files]',
    };
    Object.entries(pickerMap).forEach(([button, picker]) => {
      $(button)?.addEventListener('click', () => {
        if (attachMenu) attachMenu.hidden = true;
        attachOpen?.setAttribute('aria-expanded', 'false');
        updateComposer();
        $(picker)?.click();
      });
    });
    root.querySelectorAll(
      '[data-mk-mark-files],[data-mk-mark-photo],[data-mk-mark-gallery]',
    ).forEach((picker) => {
      picker.addEventListener('change', () => {
        addFiles(picker.files);
        picker.value = '';
      });
    });

    function alignFocusedComposer() {
      const viewport = window.visualViewport;
      const offset = viewport && root.classList.contains('mk-mark-writing')
        ? Math.max(0, window.innerHeight - viewport.height - viewport.offsetTop)
        : 0;
      root.style.setProperty('--mk-mark-keyboard-offset', offset + 'px');
    }

    function updateComposer() {
      const count = $('[data-mk-mark-count]');
      const send = $('[data-mk-mark-send]');
      const hasParts = hasLocalReferences() || typedLinks().length > 0;
      const maxLength = hasParts && !consent ? 20000 : MAX_TEXT;
      if (count) {
        count.hidden = input.value.length < maxLength - (maxLength === 600 ? 100 : 200);
        count.textContent = input.value.length + '/' + maxLength;
      }
      if (send) send.disabled = sending || received ||
        (!input.value.trim() && !hasParts) ||
        input.value.length > maxLength;
      const stopSend = $('[data-mk-mark-cancel-send]');
      if (stopSend) {
        stopSend.hidden = !sending || !intakeController;
        stopSend.disabled = cancellingIntake;
        stopSend.textContent = cancellingIntake ? 'Vérification…' : 'Annuler l’envoi';
      }
      root.classList.toggle(
        'mk-mark-writing',
        document.activeElement === input ||
          (attachMenu && !attachMenu.hidden) ||
          (speechPanel && !speechPanel.hidden),
      );
      alignFocusedComposer();
    }

    input.addEventListener('input', () => {
      resetConsent();
      persist();
      renderReferences();
      updateComposer();
      preserveActiveDraft();
      announce(input.value.length > ((hasLocalReferences() || typedLinks().length) ? 20000 : MAX_TEXT)
        ? 'Raccourcissez votre demande avant de continuer.'
        : '');
    });
    input.addEventListener('focus', updateComposer);
    input.addEventListener('blur', updateComposer);

    $('[data-mk-mark-clear-selection]')?.addEventListener('click', () => {
      $('[data-mk-mark-selected]')?.remove();
      resetConsent();
      input.focus();
    });

    // A single browser recording session, not an OS dictation loop.
    const voiceButton = $('[data-mk-mark-voice]');
    const speechPanel = $('[data-mk-mark-dictation]');
    const status = $('[data-mk-mark-speech-status]');
    const pause = $('[data-mk-mark-speech-pause]');
    const stop = $('[data-mk-mark-speech-stop]');
    const attachAudio = $('[data-mk-mark-speech-use]');
    const transcribeAudio = $('[data-mk-mark-speech-transcribe]');
    const transcriptionEndpoint = '/api/v1/me/mark/transcription/';
    const canTranscribeAudio = root.dataset.mkMarkContext !== 'space';
    const supportsRecording = typeof window.MediaRecorder === 'function' &&
      Boolean(navigator.mediaDevices?.getUserMedia);
    let stream = null;
    let recorder = null;
    let audioTimer = null;
    let seconds = 0;
    let chunks = [];
    let readyAudio = null;
    let audioRevision = 0;
    let discardOnStop = false;

    function audioClock() {
      return String(Math.floor(seconds / 60)).padStart(2, '0') +
        ':' + String(seconds % 60).padStart(2, '0');
    }
    function audioStatus(text) {
      if (status) status.textContent = text;
    }
    function releaseMicrophone() {
      if (audioTimer) clearInterval(audioTimer);
      audioTimer = null;
      stream?.getTracks().forEach((track) => track.stop());
      stream = null;
    }
    function closeDictation(keep = false) {
      audioRevision += 1;
      discardOnStop = !keep;
      if (recorder && recorder.state !== 'inactive') {
        try { recorder.stop(); } catch (_) {}
      }
      releaseMicrophone();
      recorder = null;
      readyAudio = null;
      chunks = [];
      if (speechPanel) speechPanel.hidden = true;
      if (attachAudio) attachAudio.hidden = true;
      if (transcribeAudio) transcribeAudio.hidden = true;
      if (stop) stop.disabled = true;
      if (pause) pause.disabled = true;
      alignFocusedComposer();
    }
    function finalizeRecording(active) {
      if (recorder !== active) return;
      releaseMicrophone();
      recorder = null;
      if (discardOnStop) {
        chunks = [];
        readyAudio = null;
        return;
      }
      const mime = active.mimeType || 'audio/webm';
      const blob = new Blob(chunks, { type: mime });
      chunks = [];
      if (!blob.size || blob.size > MAX_FILE_BYTES) {
        readyAudio = null;
        audioStatus('Enregistrement indisponible');
        return;
      }
      const ext = mime.includes('mp4') ? 'm4a' : 'webm';
      readyAudio = new File(
        [blob], 'Audio-Mark-' + Date.now() + '.' + ext,
        { type: mime },
      );
      audioStatus('Audio · ' + audioClock());
      if (pause) pause.hidden = true;
      if (stop) stop.hidden = true;
      if (attachAudio) attachAudio.hidden = false;
      if (transcribeAudio) transcribeAudio.hidden = !canTranscribeAudio;
    }
    async function startRecording() {
      if (!supportsRecording || recorder || !speechPanel || sending) return;
      audioRevision += 1;
      discardOnStop = false;
      chunks = [];
      readyAudio = null;
      seconds = 0;
      speechPanel.hidden = false;
      if (attachAudio) attachAudio.hidden = true;
      if (transcribeAudio) transcribeAudio.hidden = true;
      if (stop) {
        stop.hidden = false;
        stop.disabled = true;
      }
      if (pause) {
        pause.hidden = false;
        pause.disabled = true;
      }
      audioStatus('Microphone…');
      try {
        const acquired = await navigator.mediaDevices.getUserMedia({
          audio: { echoCancellation: true, noiseSuppression: true },
          video: false,
        });
        if (!root.isConnected || document.hidden || speechPanel.hidden) {
          acquired.getTracks().forEach((track) => track.stop());
          return;
        }
        stream = acquired;
        const mime = ['audio/webm;codecs=opus', 'audio/mp4']
          .find((type) => window.MediaRecorder.isTypeSupported?.(type) === true);
        const active = mime
          ? new window.MediaRecorder(acquired, { mimeType: mime })
          : new window.MediaRecorder(acquired);
        recorder = active;
        active.ondataavailable = (event) => {
          if (event.data?.size) chunks.push(event.data);
        };
        active.onstop = () => finalizeRecording(active);
        active.onerror = () => {
          audioStatus('Enregistrement interrompu');
          releaseMicrophone();
        };
        active.start(1000);
        if (pause) pause.disabled = false;
        if (stop) stop.disabled = false;
        audioStatus('En cours · ' + audioClock());
        audioTimer = setInterval(() => {
          if (active.state !== 'recording') return;
          seconds += 1;
          audioStatus('En cours · ' + audioClock());
          if (seconds >= 600) active.stop();
        }, 1000);
      } catch (_) {
        releaseMicrophone();
        recorder = null;
        audioStatus('Microphone indisponible');
        if (pause) pause.disabled = true;
        if (stop) stop.disabled = true;
      }
      alignFocusedComposer();
    }
    if (supportsRecording && voiceButton && speechPanel) {
      voiceButton.hidden = false;
      voiceButton.addEventListener('click', startRecording);
      pause?.addEventListener('click', () => {
        if (!recorder) return;
        if (recorder.state === 'recording') {
          recorder.pause();
          audioStatus('En pause · ' + audioClock());
          pause.title = 'Reprendre';
          pause.setAttribute('aria-label', 'Reprendre');
        } else if (recorder.state === 'paused') {
          recorder.resume();
          audioStatus('En cours · ' + audioClock());
          pause.title = 'Pause';
          pause.setAttribute('aria-label', 'Pause');
        }
      });
      stop?.addEventListener('click', () => {
        if (recorder && recorder.state !== 'inactive') recorder.stop();
      });
      attachAudio?.addEventListener('click', () => {
        if (!readyAudio) return;
        const countBefore = attachments.length;
        addFiles([readyAudio]);
        if (attachments.length > countBefore) {
          closeDictation(true);
          void sendMultimodal();
        }
      });
      transcribeAudio?.addEventListener('click', async () => {
        if (!readyAudio || !canTranscribeAudio || transcribeAudio.disabled) return;
        const audio = readyAudio;
        const revision = audioRevision;
        transcribeAudio.disabled = true;
        audioStatus('Transcription…');
        try {
          const formData = new FormData();
          formData.append('audio', audio);
          const token = form.querySelector('[name="csrfmiddlewaretoken"]')?.value;
          const response = await fetch(transcriptionEndpoint, {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
              Accept: 'application/json',
              ...(token ? { 'X-CSRFToken': token } : {}),
            },
            body: formData,
          });
          if (!response.ok) throw new Error('No available transcription');
          const payload = await response.json();
          const transcript = payload?.data?.text;
          if (typeof transcript !== 'string' || !transcript.trim()) {
            throw new Error('Empty transcription');
          }
          if (revision !== audioRevision || readyAudio !== audio ||
              !root.isConnected) return;
          // Read the latest editor after the request. Never replace or
          // truncate what was typed while transcription was running.
          const text = transcript.trim();
          const existing = input.value;
          const separator = existing && !/\s$/.test(existing) ? '\n' : '';
          input.value = existing + separator + text;
          input.dispatchEvent(new Event('input', { bubbles: true }));
          persist();
          closeDictation(false);
          input.focus();
        } catch (_) {
          audioStatus('Transcription indisponible. Réessayez.');
        } finally {
          transcribeAudio.disabled = false;
        }
      });
      $('[data-mk-mark-speech-cancel]')?.addEventListener('click', () => {
        closeDictation(false);
      });
    }

    function proceedWithText() {
      if (!input.value.trim()) {
        announce('Écrivez une demande avant de continuer avec le texte seul.');
        return;
      }
      consent = true;
      const panel = $('[data-mk-mark-text-consent]');
      if (panel) panel.hidden = true;
      if (submission && form.contains(submission)) form.requestSubmit(submission);
      else form.requestSubmit();
    }

    const fileIdentities = new WeakMap();
    function fileIdentity(file) {
      if (!fileIdentities.has(file)) {
        fileIdentities.set(file, String(Date.now()) + ':' + Math.random());
      }
      return fileIdentities.get(file);
    }
    function newRequestKey() {
      if (window.crypto?.randomUUID) return window.crypto.randomUUID();
      if (!window.crypto?.getRandomValues) throw new Error('Secure random unavailable');
      const bytes = new Uint8Array(16);
      window.crypto.getRandomValues(bytes);
      return Array.from(bytes, (x) => x.toString(16).padStart(2, '0')).join('');
    }
    function markContext() {
      const selected = {};
      for (const field of ['kind', 'id', 'family']) {
        const value = form.elements.namedItem('selected_' + field)?.value;
        if (value) selected[field] = value;
      }
      const result = {};
      if (Object.keys(selected).length) result.selected = selected;
      const responsibility = root.dataset.mkMarkResponsibility;
      if (root.dataset.mkMarkContext === 'space' && responsibility && responsibility !== 'all') {
        result.responsibility = responsibility;
      }
      return result;
    }
    function receiptUrl(id) {
      if (!intakeUrl || !/^[0-9a-f-]{36}$/i.test(id)) return null;
      return intakeUrl + encodeURIComponent(id) + '/';
    }

    function receiptButton(label, handler) {
      const node = document.createElement('button');
      node.type = 'button';
      node.className = 'mk-action-button';
      node.dataset.variant = 'secondary';
      node.textContent = label;
      node.addEventListener('click', handler);
      return node;
    }

    function receiptLink(label, path) {
      // A receipt never supplies a new navigation origin.
      if (typeof path !== 'string' || !path.startsWith('/') ||
          path.startsWith('//') || path.includes('\\')) return null;
      const node = document.createElement('a');
      node.className = 'mk-action-button';
      node.dataset.variant = 'secondary';
      node.textContent = label;
      node.href = path;
      return node;
    }

    function showCurrentReceipt(id) {
      const url = receiptUrl(id);
      if (!receiptPanel || !url) return;
      currentReceiptId = id;
      try { sessionStorage.setItem(currentReceiptKey, id); } catch (_) {}
      receiptPanel.replaceChildren();
      receiptPanel.hidden = false;
      receiptPanel.append(receiptButton('Consulter et continuer', () => inspectCurrentReceipt(id)));
      receiptPanel.append(receiptButton('Fermer', () => {
        currentReceiptId = null;
        try { sessionStorage.removeItem(currentReceiptKey); } catch (_) {}
        receiptPanel.hidden = true;
        receiptPanel.replaceChildren();
      }));
    }

    async function inspectCurrentReceipt(id) {
      const url = receiptUrl(id);
      if (!url || id !== currentReceiptId) return;
      try {
        const response = await fetch(url + '?inspect=1', {
          credentials: 'same-origin', headers: {Accept: 'application/json'},
        });
        if (!response.ok) throw new Error('Receipt unavailable');
        const payload = (await response.json()).data;
        if (id !== currentReceiptId || !root.isConnected) return;
        showCurrentReceipt(id);
        if (payload.state !== 'received' || !payload.inspection) {
          receiptPanel.append(document.createTextNode(' Cette demande n’est plus disponible.'));
          return;
        }
        const list = document.createElement('div');
        list.className = 'mk-mark-starts';
        for (const item of payload.inspection.items || []) {
          const row = document.createElement('div');
          row.className = 'mk-panel p-3';
          const title = document.createElement('strong');
          title.textContent = item.filename || (item.kind === 'url' ? 'Lien' : 'Texte');
          row.append(title);
          const preview = typeof item.text === 'string' ? item.text : item.url;
          if (preview) {
            const body = document.createElement('p');
            body.textContent = preview + (item.truncated ? '…' : '');
            row.append(body);
            if (typeof item.text === 'string') {
              row.append(receiptButton('Utiliser ce texte', () => {
                if (input.value.trim() && input.value !== preview) {
                  announce('Enregistrez ou effacez votre brouillon avant de reprendre ce texte.');
                  return;
                }
                input.value = preview;
                input.dispatchEvent(new Event('input', {bubbles: true}));
                input.focus();
              }));
            }
          }
          if (item.can_download) {
            const link = receiptLink('Télécharger', url + '?download_capture=' + encodeURIComponent(item.capture_id));
            if (link) row.append(link);
          }
          if (item.discovery) {
            const link = receiptLink('Voir cette possibilité', item.discovery.web);
            if (link) row.append(link);
          }
          const ownerRef = item.owner_reference;
          if (ownerRef) {
            const link = receiptLink(ownerRef.label || 'Ouvrir cet élément', ownerRef.web);
            if (link) row.append(link);
          }
          const dossierContinuations = item.dossier_continuations;
          if (dossierContinuations) {
            for (const dossier of dossierContinuations.linked || []) {
              const link = receiptLink('Dossier lié : ' + dossier.label, dossier.web);
              if (link) row.append(link);
            }
            if (dossierContinuations.choices?.length) {
              const selectDossier = document.createElement('select');
              selectDossier.className = 'mk-interaction-field';
              selectDossier.setAttribute('aria-label', 'Dossier de destination');
              selectDossier.append(new Option('Choisir un dossier', ''));
              for (const dossier of dossierContinuations.choices)
                selectDossier.append(new Option(dossier.label, dossier.id));
              const actionDossier = receiptButton('Relier cette démarche au dossier', async () => {
                if (!selectDossier.value || actionDossier.disabled || id !== currentReceiptId) return;
                const dossierId = selectDossier.value;
                actionDossier.disabled = true;
                const token = form.elements.namedItem('csrfmiddlewaretoken')?.value;
                try {
                  const reply = await fetch(url, {
                    method: 'POST', credentials: 'same-origin',
                    headers: {'Content-Type': 'application/json', Accept: 'application/json',
                      ...(token ? {'X-CSRFToken': token} : {})},
                    body: JSON.stringify({action: 'link_journey_to_dossier',
                      capture_id: item.capture_id, dossier_id: dossierId}),
                  });
                  const outcome = reply.ok && (await reply.json()).data;
                  if (!outcome || outcome.action_confirmed !== true ||
                      outcome.capture_id !== item.capture_id || outcome.dossier_id !== dossierId ||
                      outcome.journey_id !== ownerRef.id || !outcome.link_id) {
                    throw new Error('Not confirmed');
                  }
                  await inspectCurrentReceipt(id);
                } catch (_) {
                  announce('Lien non confirmé. Vérifiez le dossier ou réessayez.');
                } finally { actionDossier.disabled = false; }
              });
              const consequence = document.createElement('small');
              consequence.textContent = 'La démarche reste autonome, avec ses autorisations.';
              row.append(selectDossier, consequence, actionDossier);
            }
          }
          if (item.journey_web) {
            const link = receiptLink('Voir la démarche', item.journey_web);
            if (link) row.append(link);
          }
          if (item.space_journey_id && item.space_journey_label) {
            const confirmed = document.createElement('p');
            confirmed.textContent = 'Document ajouté à la démarche : ' + item.space_journey_label;
            row.append(confirmed);
            const link = receiptLink('Voir la démarche de cet Espace', item.space_journey_web);
            if (link) row.append(link);
          }
          if (item.space_document_web) {
            const link = receiptLink('Voir le document de cet Espace', item.space_document_web);
            if (link) row.append(link);
          }
          if (item.can_save_space_document) {
            const action = receiptButton('Conserver dans les documents confidentiels de cet Espace', async () => {
              if (action.disabled || id !== currentReceiptId) return;
              action.disabled = true;
              const token = form.elements.namedItem('csrfmiddlewaretoken')?.value;
              try {
                const reply = await fetch(url, {
                  method: 'POST', credentials: 'same-origin',
                  headers: {'Content-Type': 'application/json', Accept: 'application/json',
                    ...(token ? {'X-CSRFToken': token} : {})},
                  body: JSON.stringify({action: 'save_space_document', capture_id: item.capture_id}),
                });
                const outcome = reply.ok && (await reply.json()).data;
                if (!outcome || outcome.action_confirmed !== true ||
                    outcome.capture_id !== item.capture_id || !outcome.space_document_id) {
                  throw new Error('Not confirmed');
                }
                await inspectCurrentReceipt(id);
              } catch (_) {
                announce('Document non confirmé. Vérifiez vos droits ou réessayez.');
              } finally { action.disabled = false; }
            });
            row.append(action);
          }
          if (item.can_attach && payload.inspection.journeys?.length) {
            const select = document.createElement('select');
            select.className = 'mk-interaction-field';
            select.setAttribute('aria-label', 'Démarche de destination');
            const placeholder = document.createElement('option');
            placeholder.value = '';
            placeholder.textContent = 'Choisir une démarche';
            select.append(placeholder);
            for (const journey of payload.inspection.journeys) {
              const option = document.createElement('option');
              option.value = journey.id;
              option.textContent = journey.label;
              select.append(option);
            }
            const action = receiptButton('Ajouter à cette démarche', async () => {
              if (!select.value || action.disabled || id !== currentReceiptId) return;
              action.disabled = true;
              const journeyId = select.value;
              const token = form.elements.namedItem('csrfmiddlewaretoken')?.value;
              try {
                const reply = await fetch(url, {
                  method: 'POST', credentials: 'same-origin',
                  headers: {'Content-Type': 'application/json', Accept: 'application/json',
                    ...(token ? {'X-CSRFToken': token} : {})},
                  body: JSON.stringify({action: 'add_to_journey',
                    capture_id: item.capture_id, journey_id: journeyId}),
                });
                const outcome = reply.ok && (await reply.json()).data;
                if (!outcome || outcome.action_confirmed !== true ||
                    outcome.capture_id !== item.capture_id || outcome.journey_id !== journeyId) {
                  throw new Error('Not confirmed');
                }
                await inspectCurrentReceipt(id);
              } catch (_) {
                announce('Ajout non confirmé. Vérifiez la démarche ou réessayez.');
              } finally { action.disabled = false; }
            });
            const consequence = document.createElement('small');
            consequence.textContent = 'L’élément sera visible selon les droits de la démarche.';
            row.append(select, consequence, action);
          }
          list.append(row);
        }
        receiptPanel.append(list);
      } catch (_) {
        if (id === currentReceiptId) announce('Impossible de consulter cette demande. Réessayez.');
      }
    }

    try {
      const existing = sessionStorage.getItem(currentReceiptKey);
      if (existing) showCurrentReceipt(existing);
    } catch (_) { /* Current receipt remains accessible after another verified send. */ }

    function acknowledgeReceipt(revision, receipt) {
      // This key belongs to a complete, confirmed batch, never to a new
      // intention. A concurrent edit keeps its draft and its private files.
      requestKey = null;
      requestFingerprint = null;
      if (!root.isConnected) return;
      if (revision !== editRevision) {
        received = false;
        announce('La demande précédente a été reçue. Votre modification reste à envoyer.', 'receipt');
        showCurrentReceipt(receipt.receipt_id);
        updateComposer();
        return;
      }
      activeDraftId = null;
      void queueDraftWrite(() => draftStore('readwrite', store => store.delete(activeId))).catch(() => announce('Demande reçue. La composition locale reste disponible.', 'receipt'));
      // Clear only the submitted browser composer, not the user's source
      // media or Sharing's private staged files. The receipt is retained by
      // Sharing and can be read again with ?recent=1.
      closePreview();
      closeAssetForm();
      input.value = '';
      links = [];
      attachments = [];
      const selected = $('[data-mk-mark-selected]');
      selected?.remove();
      received = false;
      consent = false;
      offerFallback = false;
      const panel = $('[data-mk-mark-text-consent]');
      if (panel) panel.hidden = true;
      renderReferences();
      announce('Demande reçue.', 'receipt');
      showCurrentReceipt(receipt.receipt_id);
      try { window.sessionStorage.removeItem(draftKey); } catch (_) {}
      setSaved(false);
      updateComposer();
    }
    async function sendMultimodal() {
      if (!intakeUrl || sending || draftBusy) return;
      if (speechPanel && !speechPanel.hidden) {
        announce('Terminez ou annulez l’enregistrement avant l’envoi.');
        return;
      }
      const allLinks = [...new Set([...links, ...typedLinks()])];
      const fingerprint = JSON.stringify({
        text: input.value,
        links: allLinks,
        files: attachments.map(fileIdentity),
        context: markContext(),
      });
      if (fingerprint !== requestFingerprint) {
        requestKey = null;
        requestFingerprint = fingerprint;
      }
      try {
        if (!requestKey) requestKey = newRequestKey();
      } catch (_) {
        announce('Envoi indisponible pour le moment.');
        return;
      }
      const revision = editRevision;
      const formData = new FormData();
      formData.append('request_key', requestKey);
      formData.append('text', input.value);
      formData.append('links', JSON.stringify(allLinks));
      formData.append('context', JSON.stringify(markContext()));
      for (const file of attachments) formData.append('files', file, file.name);
      const token = form.elements.namedItem('csrfmiddlewaretoken')?.value;
      const controller = new AbortController();
      intakeController = controller;
      cancellingIntake = false;
      sending = true;
      announce('');
      updateComposer();
      try {
        await saveActiveDraft();
        const response = await fetch(intakeUrl, {
          method: 'POST', credentials: 'same-origin',
          headers: { Accept: 'application/json', ...(token ? { 'X-CSRFToken': token } : {}) },
          body: formData,
          signal: controller.signal,
        });
        if (!response.ok) {
          const error = new Error('Reception rejected');
          error.status = response.status;
          throw error;
        }
        const payload = await response.json();
        if (payload?.data?.state !== 'received' || !payload?.data?.receipt_id) {
          throw new Error('Receipt missing');
        }
        acknowledgeReceipt(revision, payload.data);
      } catch (error) {
        const status = error?.status;
        const uncertain = !status || status >= 500 ||
          [408, 409, 425, 429].includes(status);
        if (uncertain) {
          try {
            const verify = await fetch(intakeUrl + '?request_key=' + encodeURIComponent(requestKey), {
              credentials: 'same-origin',
              headers: { Accept: 'application/json' },
            });
            if (verify.ok) {
              const payload = await verify.json();
              if (payload?.data?.state === 'received' && payload?.data?.receipt_id) {
                acknowledgeReceipt(revision, payload.data);
                return;
              }
            }
          } catch (_) { /* No verified receipt: keep the full intent locally. */ }
        }
        if (!received) {
          announce(uncertain ? 'Réception à confirmer. Réessayez.' :
            'Envoi impossible. Vérifiez votre demande et réessayez.');
          // A server error never proves that files are incompatible.
          offerFallback = false;
          const panel = $('[data-mk-mark-text-consent]');
          if (panel) panel.hidden = true;
        }
      } finally {
        intakeController = null;
        cancellingIntake = false;
        sending = false;
        updateComposer();
      }
    }

    $('[data-mk-mark-cancel-send]')?.addEventListener('click', () => {
      if (!intakeController || !sending || cancellingIntake) return;
      cancellingIntake = true;
      intakeController.abort();
      announce('Envoi interrompu. Vérification de la réception…');
      updateComposer();
    });

    form.addEventListener('submit', (event) => {
      // Do not hijack confirmation/clarification actions owned by Mark.
      // Only the primary compose action sends an intake bundle.
      if (event.submitter &&
          !event.submitter.hasAttribute('data-mk-mark-send')) return;
      if (sending || received || draftBusy) {
        event.preventDefault();
        return;
      }
      if (speechPanel && !speechPanel.hidden) {
        event.preventDefault();
        announce('Terminez ou annulez l’enregistrement avant l’envoi.');
        return;
      }
      const hasParts = hasLocalReferences() || typedLinks().length > 0;
      const maxLength = hasParts && !consent ? 20000 : MAX_TEXT;
      if ((!input.value.trim() && !hasParts) || input.value.length > maxLength) {
        event.preventDefault();
        announce(input.value.length > maxLength
          ? 'Raccourcissez votre demande avant de continuer.'
          : 'Ajoutez du texte ou une pièce.');
        return;
      }
      if (hasParts && !consent) {
        event.preventDefault();
        void sendMultimodal();
      } else {
        persist();
      }
    });

    $('[data-mk-mark-confirm-text]')?.addEventListener('click', proceedWithText);
    $('[data-mk-mark-keep-draft]')?.addEventListener('click', () => {
      const panel = $('[data-mk-mark-text-consent]');
      if (panel) panel.hidden = true;
      input.focus();
    });

    $('[data-mk-mark-save]')?.addEventListener('click', async () => {
      if (sending || draftBusy || (speechPanel && !speechPanel.hidden)) return;
      if (!input.value.trim() && !hasLocalReferences()) return;
      draftBusy = true;
      const revision = editRevision;
      try {
        await saveCurrentDraft();
        if (revision === editRevision) resetDraftEditor();
        announce('Brouillon enregistré sur cet appareil.', 'receipt');
      } catch (_) { announce('Impossible d’enregistrer le brouillon sur cet appareil.'); }
      finally { draftBusy = false; }
    });
    $('[data-mk-mark-drafts-open]')?.addEventListener('click', () => void showDrafts());
    $('[data-mk-mark-drafts-close]')?.addEventListener('click', () => $('[data-mk-mark-drafts]')?.close());

    $('[data-mk-mark-clear]')?.addEventListener('click', () => {
      if (sending || draftBusy || !window.confirm('Effacer la composition actuelle ? Les brouillons enregistrés restent disponibles.')) return;
      activeDraftId = null;
      void queueDraftWrite(() => draftStore('readwrite', store => store.delete(activeId))).catch(() => announce('Suppression locale impossible.'));
      closePreview();
      closeAssetForm();
      if (speechPanel && !speechPanel.hidden) closeDictation(false);
      input.value = '';
      links = [];
      attachments = [];
      resetConsent();
      try { window.sessionStorage.removeItem(draftKey); } catch (_) {}
      setSaved(false);
      renderReferences();
      announce('');
      updateComposer();
      input.focus();
    });

    $('[data-mk-mark-float]')?.addEventListener('click', () => {
      previousFocus = document.activeElement;
      setMode('floating');
    });
    $('[data-mk-mark-minimize]')?.addEventListener('click', () => setMode('minimized'));
    $('[data-mk-mark-inline]')?.addEventListener('click', () => setMode('inline'));
    $('[data-mk-mark-restore]')?.addEventListener('click', () => setMode('floating'));

    root.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && mode === 'floating') {
        event.preventDefault();
        setMode('inline');
      }
    });
    function handleResize() {
      if (!window.matchMedia('(min-width: 1200px)').matches && mode !== 'inline') {
        setMode('inline');
      }
    }
    function stopHiddenDictation() {
      if (document.hidden && speechPanel && !speechPanel.hidden) {
        closeDictation(false);
      }
    }
    function teardown() {
      intakeController?.abort();
      window.removeEventListener('resize', handleResize);
      window.visualViewport?.removeEventListener('resize', alignFocusedComposer);
      window.visualViewport?.removeEventListener('scroll', alignFocusedComposer);
      document.removeEventListener('visibilitychange', stopHiddenDictation);
      document.removeEventListener('htmx:beforeSwap', beforeSwap);
      window.removeEventListener('pagehide', teardown);
      closeDictation(false);
      closePreview();
      for (const url of thumbnailUrls.values()) URL.revokeObjectURL(url);
      thumbnailUrls.clear();
    }
    function beforeSwap(event) {
      const target = event.detail?.target || event.target;
      if (target && (target === root || target.contains?.(root))) teardown();
    }
    window.addEventListener('resize', handleResize);
    window.visualViewport?.addEventListener('resize', alignFocusedComposer);
    window.visualViewport?.addEventListener('scroll', alignFocusedComposer);
    document.addEventListener('visibilitychange', stopHiddenDictation);
    document.addEventListener('htmx:beforeSwap', beforeSwap);
    window.addEventListener('pagehide', teardown);
    updateComposer();
    // Restore the private working slot, including media, after reopening Mark.
    const revisionAtRestore = editRevision;
    void draftStore('readonly', store => store.get(activeId)).then(draft => {
      if (!draft || draft.scope !== draftScope || !root.isConnected ||
          revisionAtRestore !== editRevision || sending || draftBusy) return;
      applyDraft(draft);
    }).catch(() => {});
    // Named drafts are durable only after an explicit local save.
  }

  function scan(container = document) {
    if (container.matches?.('[data-mk-mark-root]')) init(container);
    container.querySelectorAll?.('[data-mk-mark-root]').forEach(init);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => scan(), { once: true });
  } else {
    scan();
  }
  document.addEventListener('htmx:afterSwap', (event) => scan(event.detail?.target || document));
})();
