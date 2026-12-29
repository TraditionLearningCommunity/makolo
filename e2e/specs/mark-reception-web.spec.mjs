import { expect, test } from '../fixtures/makolo.mjs';
import { login } from '../helpers/auth.mjs';

const ONE_PIXEL_PNG = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/l0cAAAAASUVORK5CYII=',
  'base64',
);
const intakeEndpoint = /\/api\/v1\/me\/mark\/intake\/(?:\?.*)?$/;

function photo(name) {
  return { name, mimeType: 'image/png', buffer: ONE_PIXEL_PNG };
}

function receivedReply(id = 'confirmed-batch') {
  return {
    data: {
      state: 'received',
      receipt_id: id,
      capture_count: 2,
      file_count: 2,
      action_confirmed: false,
      processing_state: 'staged',
      interpretation_confirmed: false,
      message: 'Demande reçue.',
    },
  };
}

test('Web Mark clears only a verified media batch and permits a new intention', async ({ page }) => {
  await login(page, 'participant@e2e.makolo.test');
  let posts = 0;
  await page.route(intakeEndpoint, async (route) => {
    if (route.request().method() !== 'POST') return route.continue();
    posts += 1;
    expect(route.request().headers()['content-type']).toContain('multipart/form-data');
    await route.fulfill({ status: 201, contentType: 'application/json', body: JSON.stringify(receivedReply('batch-' + posts)) });
  });
  await page.goto('/mark/');
  const form = page.locator('[data-mk-mark-form]');
  const tiles = page.locator('[data-mk-mark-references] .mk-mark-file-tile');
  await page.locator('[data-mk-mark-files]').setInputFiles([photo('premiere.png'), photo('seconde.png')]);
  await expect(tiles).toHaveCount(2);
  await form.locator('[data-mk-mark-send]').click();
  await expect(tiles).toHaveCount(0);
  await expect(form.locator('textarea')).toBeEmpty();
  const feedback = form.locator('[data-mk-mark-feedback]');
  await expect(feedback).toHaveText('Demande reçue.');
  await expect(feedback).toHaveAttribute('data-state', 'receipt');
  await expect(form.locator('[data-mk-mark-send]')).toBeDisabled();
  expect(posts).toBe(1);

  await page.locator('[data-mk-mark-files]').setInputFiles(photo('troisieme.png'));
  await expect(tiles).toHaveCount(1);
  await expect(form.locator('[data-mk-mark-send]')).toBeEnabled();
  await form.locator('[data-mk-mark-send]').click();
  await expect(tiles).toHaveCount(0);
  expect(posts).toBe(2);


});

test('Web Mark does not erase a changed draft when an earlier upload is accepted', async ({ page }) => {
  await login(page, 'participant@e2e.makolo.test');
  let acceptUpload;
  await page.route(intakeEndpoint, async (route) => {
    if (route.request().method() !== 'POST') return route.continue();
    await new Promise((resolve) => { acceptUpload = resolve; });
    await route.fulfill({ status: 201, contentType: 'application/json', body: JSON.stringify(receivedReply()) });
  });
  await page.goto('/mark/');
  const input = page.locator('[data-mk-mark-form] textarea');
  await page.locator('[data-mk-mark-files]').setInputFiles(photo('premiere.png'));
  await page.locator('[data-mk-mark-send]').click();
  await expect(page.locator('[data-mk-mark-send]')).toBeDisabled();
  await expect.poll(() => Boolean(acceptUpload)).toBe(true);

  await input.fill('Texte nouveau, non transmis');
  acceptUpload();
  await expect(page.locator('[data-mk-mark-feedback]')).toContainText('Votre modification reste à envoyer');
  await expect(input).toHaveValue('Texte nouveau, non transmis');
  await expect(page.locator('[data-mk-mark-references] .mk-mark-file-tile')).toHaveCount(1);
  await expect(page.locator('[data-mk-mark-send]')).toBeEnabled();
});

test('an uncertain transfer keeps private files and the same retry key', async ({ page, networkFaults }) => {
  await login(page, 'participant@e2e.makolo.test');
  networkFaults.expectOnce({ method: 'POST', path: '/api/v1/me/mark/intake/', error: 'net::ERR_FAILED' });
  let attempts = 0;
  const keys = [];
  await page.route(intakeEndpoint, async (route) => {
    const request = route.request();
    if (request.method() === 'GET') {
      await route.fulfill({ status: 404, contentType: 'application/json', body: '{"detail":"Not found."}' });
      return;
    }
    if (request.method() !== 'POST') return route.continue();
    attempts += 1;
    const body = request.postDataBuffer()?.toString('utf8') || '';
    const found = body.match(/name="request_key"[^\r\n]*\r?\n\r?\n([^\r\n]+)/);
    expect(found).not.toBeNull();
    keys.push(found[1]);
    if (attempts === 1) {
      await route.abort('failed');
      return;
    }
    await route.fulfill({ status: 201, contentType: 'application/json', body: JSON.stringify(receivedReply('recovered-batch')) });
  });
  await page.goto('/mark/');
  await page.locator('[data-mk-mark-files]').setInputFiles(photo('preserved.png'));
  await page.locator('[data-mk-mark-send]').click();
  await expect(page.locator('[data-mk-mark-feedback]')).toContainText('Réception à confirmer');
  await expect(page.locator('[data-mk-mark-references] .mk-mark-file-tile')).toHaveCount(1);
  await expect(page.locator('[data-mk-mark-send]')).toBeEnabled();

  await page.locator('[data-mk-mark-send]').click();
  await expect(page.locator('[data-mk-mark-feedback]')).toHaveText('Demande reçue.');
  await expect(page.locator('[data-mk-mark-references] .mk-mark-file-tile')).toHaveCount(0);
  expect(attempts).toBe(2);
  expect(keys[0]).toBe(keys[1]);
});

test('Web Mark can send recorded audio directly and receive it as a normal file', async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'mediaDevices', {
      configurable: true,
      value: {
        getUserMedia: async () => ({
          getTracks: () => [{ stop() {} }],
        }),
      },
    });
    window.MediaRecorder = class {
      static isTypeSupported(type) { return type.startsWith('audio/webm'); }
      constructor() { this.mimeType = 'audio/webm'; this.state = 'inactive'; }
      start() { this.state = 'recording'; }
      stop() {
        this.state = 'inactive';
        this.ondataavailable?.({
          data: new Blob([Uint8Array.from([0x1a, 0x45, 0xdf, 0xa3, 0, 1, 2, 3])], { type: 'audio/webm' }),
        });
        this.onstop?.();
      }
      pause() { this.state = 'paused'; }
      resume() { this.state = 'recording'; }
    };
  });
  await login(page, 'participant@e2e.makolo.test');
  let uploadHasAudio = false;
  await page.route(intakeEndpoint, async (route) => {
    if (route.request().method() !== 'POST') return route.continue();
    const data = route.request().postDataBuffer()?.toString('utf8') || '';
    uploadHasAudio = data.includes('Audio-Mark-') && data.includes('audio/webm');
    await route.fulfill({ status: 201, contentType: 'application/json', body: JSON.stringify(receivedReply('audio-batch')) });
  });
  await page.goto('/mark/');
  await page.locator('[data-mk-mark-voice]').click();
  await expect(page.locator('[data-mk-mark-dictation]')).toBeVisible();
  await page.locator('[data-mk-mark-speech-stop]').click();
  await expect(page.locator('[data-mk-mark-speech-use]')).toBeVisible();
  await page.locator('[data-mk-mark-speech-use]').click();
  await expect(page.locator('[data-mk-mark-feedback]')).toHaveText('Demande reçue.');
  await expect(page.locator('[data-mk-mark-references] .mk-mark-file-tile')).toHaveCount(0);
  expect(uploadHasAudio).toBe(true);
});


test('Web Mark transcribes into editable text without submitting an intake', async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'mediaDevices', {
      configurable: true,
      value: {
        getUserMedia: async () => ({
          getTracks: () => [{ stop() {} }],
        }),
      },
    });
    window.MediaRecorder = class {
      static isTypeSupported(type) { return type.startsWith('audio/webm'); }
      constructor() { this.mimeType = 'audio/webm'; this.state = 'inactive'; }
      start() { this.state = 'recording'; }
      stop() {
        this.state = 'inactive';
        this.ondataavailable?.({
          data: new Blob([Uint8Array.from([0x1a, 0x45, 0xdf, 0xa3, 0, 1, 2, 3])], { type: 'audio/webm' }),
        });
        this.onstop?.();
      }
      pause() { this.state = 'paused'; }
      resume() { this.state = 'recording'; }
    };
  });
  await login(page, 'participant@e2e.makolo.test');
  let intakePosts = 0;
  let transcriptionPosts = 0;
  await page.route(intakeEndpoint, async route => {
    if (route.request().method() === 'POST') intakePosts += 1;
    return route.continue();
  });
  await page.route('**/api/v1/me/mark/transcription/', async route => {
    if (route.request().method() === 'POST') {
      transcriptionPosts += 1;
      await route.fulfill({ status: 200, contentType: 'application/json',
        body: JSON.stringify({ data: { text: 'Une expression transcrite.' } }) });
    } else {
      await route.fulfill({ status: 200, contentType: 'application/json',
        body: JSON.stringify({ data: { available: false } }) });
    }
  });
  await page.goto('/mark/');
  const input = page.locator('[data-mk-mark-form] textarea');
  await input.fill('Début');
  await page.locator('[data-mk-mark-voice]').click();
  await page.locator('[data-mk-mark-speech-stop]').click();
  await expect(page.locator('[data-mk-mark-speech-transcribe]')).toBeVisible();
  await page.locator('[data-mk-mark-speech-transcribe]').click();
  await expect(input).toHaveValue('Début\nUne expression transcrite.');
  await expect(page.locator('[data-mk-mark-dictation]')).toBeHidden();
  await input.fill('Texte corrigé');
  await expect(input).toHaveValue('Texte corrigé');
  expect(transcriptionPosts).toBe(1);
  expect(intakePosts).toBe(0);
});

test('Web Mark stores multiple local drafts and resumes attachments after reload', async ({ page, context, networkFaults }) => {
  await login(page, 'participant@e2e.makolo.test');
  let posts = 0;
  await page.route(intakeEndpoint, async route => {
    if (route.request().method() === 'POST') posts += 1;
    return route.continue();
  });
  await page.goto('/mark/');
  const input = page.locator('[data-mk-mark-form] textarea');
  const tiles = page.locator('[data-mk-mark-references] .mk-mark-file-tile');
  const save = page.locator('[data-mk-mark-save]');
  const list = page.locator('[data-mk-mark-drafts]');
  await input.fill('Atelier test');
  await page.locator('[data-mk-mark-files]').setInputFiles([
    photo('atelier-a.png'), photo('atelier-b.png'),
    { name: 'notes.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.4\n%%EOF') },
  ]);
  // The shell can have one background conversations GET during this deliberate
  // offline interval. Do not excuse any attempted Mark upload or static failure.
  const stopOfflineFault = networkFaults.expectOnce({ method: 'GET', path: '/api/v1/conversations/?limit=50&q=', error: 'net::ERR_INTERNET_DISCONNECTED', optional: true });
  await context.setOffline(true);
  await save.click();
  await expect(input).toBeEmpty();
  await expect(tiles).toHaveCount(0);
  await input.fill('Deuxième brouillon');
  await save.click();
  await expect(input).toBeEmpty();
  await context.setOffline(false);
  stopOfflineFault();
  await page.reload();
  await page.locator('[data-mk-mark-drafts-open]').click();
  await expect(list.locator('.mk-mark-draft-row')).toHaveCount(2);
  await list.locator('.mk-mark-draft-open').filter({ hasText: 'Atelier test' }).click();
  await expect(input).toHaveValue('Atelier test');
  await expect(tiles).toHaveCount(3);
  await page.locator('[data-mk-mark-drafts-open]').click();
  await expect(list.locator('.mk-mark-draft-row')).toHaveCount(1);
  await expect(list.locator('.mk-mark-draft-open')).toHaveText(/Deuxième brouillon/);
  await list.locator('[data-mk-mark-drafts-close]').click();
  await page.reload();
  await expect(input).toHaveValue('Atelier test');
  await expect(tiles).toHaveCount(3);
  await input.fill('Atelier modifié');
  await save.click();
  await expect(input).toBeEmpty();
  await page.locator('[data-mk-mark-drafts-open]').click();
  await expect(list.locator('.mk-mark-draft-row')).toHaveCount(2);
  page.once('dialog', dialog => dialog.accept());
  await list.getByRole('button', { name: 'Supprimer le brouillon : Atelier modifié' }).click();
  await expect(list.locator('.mk-mark-draft-row')).toHaveCount(1);
  expect(posts).toBe(0);
});

test('received TXT can be inspected and attached to an actual personal Journey without AI', async ({ page }) => {
  await login(page, 'participant@e2e.makolo.test');
  await page.goto('/mark/');
  const file = {
    name: 'mark-continuation.txt',
    mimeType: 'text/plain',
    buffer: Buffer.from('Document de recette déterministe.'),
  };
  await page.locator('[data-mk-mark-files]').setInputFiles(file);
  const receiptResponse = page.waitForResponse(response =>
    intakeEndpoint.test(response.url()) && response.request().method() === 'POST');
  await page.locator('[data-mk-mark-send]').click();
  const receipt = (await (await receiptResponse).json()).data;
  expect(receipt.state).toBe('received');
  expect(receipt.action_confirmed).toBe(false);
  const current = page.locator('[data-mk-mark-receipt]');
  await current.getByRole('button', { name: 'Consulter et continuer' }).click();
  await expect(current.getByText('Document de recette déterministe.')).toBeVisible();
  // Continue inside the same Mark composition after reload; no receipt inbox.
  await page.reload();
  await current.getByRole('button', { name: 'Consulter et continuer' }).click();
  await expect(current.getByText('Document de recette déterministe.')).toBeVisible();
  const destination = current.getByLabel('Démarche de destination');
  await expect(destination).toBeVisible();
  const journey = await destination.locator('option').nth(1).getAttribute('value');
  expect(journey).toBeTruthy();
  await destination.selectOption(journey);
  const attached = page.waitForResponse(response =>
    response.url().includes('/mark/intake/' + receipt.receipt_id + '/') &&
    response.request().method() === 'POST');
  await current.getByRole('button', {name: 'Ajouter à cette démarche'}).click();
  const action = (await (await attached).json()).data;
  expect(action.action_confirmed).toBe(true);
  expect(action.journey_id).toBe(journey);
  await expect(current.getByRole('link', {name: 'Voir la démarche'})).toBeVisible();
  await expect(current.getByRole('button', {name: 'Ajouter à cette démarche'})).toHaveCount(0);
});

test('Space Mark can explicitly conserve a private file in its institutional documents', async ({ page }) => {
  await login(page, 'owner@e2e.makolo.test');
  await page.goto('/spaces/makolo-e2e-events/mark/');
  const name = 'Qualification-Mark-Space-Q03.txt';
  await page.locator('[data-mk-mark-files]').setInputFiles({
    name, mimeType: 'text/plain', buffer: Buffer.from('Archive institutionnelle synthétique'),
  });
  await expect(page.locator('[data-mk-mark-references] .mk-mark-file-tile')).toHaveCount(1);
  await page.locator('[data-mk-mark-send]').click();
  await page.getByRole('button', {name: 'Consulter et continuer'}).click();
  await expect(page.getByText('Archive institutionnelle synthétique')).toBeVisible();
  await page.getByRole('button', {name: 'Conserver dans les documents confidentiels de cet Espace'}).click();
  const link = page.getByRole('link', {name: 'Voir le document de cet Espace'});
  await expect(link).toBeVisible();
  await page.reload();
  await page.getByRole('button', {name: 'Consulter et continuer'}).click();
  await expect(link).toBeVisible();
  await expect(page.getByRole('button', {name: 'Conserver dans les documents confidentiels de cet Espace'})).toHaveCount(0);
  await link.click();
  await expect(page.getByRole('heading', {name, exact: true})).toBeVisible();
});
