import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import test from 'node:test';
import { runInNewContext } from 'node:vm';

const root = resolve(process.env.MAKOLO_TEST_ROOT ?? '.');
const templates = [
  'templates/scanner/console.html',
  'templates/organizations/console/scanner.html',
  'templates/organizations/space/scanner.html',
];
for (const path of templates) {
  test(`${path}: image selection waits for initialization`, () => {
    const markup = readFileSync(resolve(root, path), 'utf8');
    const input = markup.match(/<input\b[^>]*\bid="qr-image"[^>]*>/)?.[0];
    assert.ok(input, 'scanner input exists');
    assert.match(input, /\bdisabled\b/);
  });
}

function initializeScanner(path, hasDecoder) {
  const nodes = new Map();
  function element(id) {
    if (!nodes.has(id)) {
      const handlers = new Map();
      let disabled = true;
      nodes.set(id, {
        dataset: { autoStart: 'false' },
        querySelector: () => ({ value: '' }),
        addEventListener: (event, handler) => handlers.set(event, handler),
        handlers,
        get disabled() { return disabled; },
        set disabled(value) {
          if (id === 'qr-image' && !value) assert.ok(handlers.has('change'));
          disabled = value;
        },
      });
    }
    return nodes.get(id);
  }
  const window = { addEventListener() {} };
  if (hasDecoder) window.QrScanner = { scanImage() {} };
  runInNewContext(readFileSync(resolve(root, path), 'utf8'), {
    window, document: { getElementById: element },
  });
  return nodes;
}
for (const path of ['frontend/src/scanner.js', 'static/dist/scanner.js']) {
  test(`${path}: ready decoder enables only after change listener`, () => {
    const nodes = initializeScanner(path, true);
    assert.equal(nodes.get('qr-image').disabled, false);
    assert.ok(nodes.get('manual-form').handlers.has('submit'));
  });
  test(`${path}: missing decoder keeps image disabled and manual handler available`, () => {
    const nodes = initializeScanner(path, false);
    assert.equal(nodes.get('qr-image').disabled, true);
    assert.ok(nodes.get('manual-form').handlers.has('submit'));
  });
}
