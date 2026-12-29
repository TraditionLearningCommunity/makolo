import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createNetworkFaultLedger } from './network-faults.mjs';

const base = 'http://127.0.0.1:8000';
const path = '/api/v1/me/mark/intake/';
const url = base + path;
const error = 'net::ERR_FAILED';
const fault = { method: 'POST', url, error };
const consoleMessage = { text: `Failed to load resource: ${error}`, url };

test('only a matching observed request consumes one exact console error', () => {
  const ledger = createNetworkFaultLedger(base);
  ledger.expectOnce({ method: 'POST', path, error });
  assert.equal(ledger.consumesConsoleError(consoleMessage), false);
  assert.equal(ledger.observeRequestFailure(fault), true);
  assert.equal(ledger.consumesConsoleError(consoleMessage), true);
  assert.equal(ledger.consumesConsoleError(consoleMessage), false);
  assert.equal(ledger.observeRequestFailure(fault), false);
  assert.deepEqual(ledger.missingRequiredFaults(), []);
});

test('wrong method, query, origin or error cannot satisfy a mandatory fault', () => {
  const ledger = createNetworkFaultLedger(base);
  ledger.expectOnce({ method: 'POST', path, error });
  for (const different of [
    { ...fault, method: 'GET' }, { ...fault, url: url + '?other=1' },
    { ...fault, url: 'https://other.example' + path }, { ...fault, error: 'net::ERR_ABORTED' },
  ]) assert.equal(ledger.observeRequestFailure(different), false);
  assert.equal(ledger.missingRequiredFaults().length, 1);
});

test('even after a matching failure, unrelated console errors remain errors', () => {
  const ledger = createNetworkFaultLedger(base);
  ledger.expectOnce({ method: 'POST', path, error });
  ledger.observeRequestFailure(fault);
  assert.equal(ledger.consumesConsoleError({ ...consoleMessage, url: base + '/static/a.js' }), false);
  assert.equal(ledger.consumesConsoleError({ ...consoleMessage, text: 'Unexpected exception' }), false);
  assert.equal(ledger.consumesConsoleError(consoleMessage), true);
});

test('an optional failure is bounded to its declared window', () => {
  const ledger = createNetworkFaultLedger(base);
  const close = ledger.expectOnce({ method: 'POST', path, error, optional: true });
  close();
  assert.equal(ledger.observeRequestFailure(fault), false);
  assert.deepEqual(ledger.missingRequiredFaults(), []);
});

test('static or external URLs and arbitrary errors cannot be declared', () => {
  const ledger = createNetworkFaultLedger(base);
  for (const entry of [
    { method: 'GET', path: '/static/a.js', error },
    { method: 'GET', path: 'https://other.example/api/v1/demo/', error },
    { method: 'POST', path, error: 'HTTP 500' },
  ]) assert.throws(() => ledger.expectOnce(entry));
});
