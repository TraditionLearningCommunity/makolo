import { readFileSync } from 'node:fs';
import { test as base, expect } from '@playwright/test';
import { createNetworkFaultLedger } from '../helpers/network-faults.mjs';

const EXPECTED_DOCUMENT_STATUS_CONSOLE = /^Failed to load resource: the server responded with a status of (403 \(Forbidden\)|404 \(Not Found\))$/;
const TILE_PNG = readFileSync(new URL('../../static/brand/apple-touch-icon.png', import.meta.url));

export const test = base.extend({
  networkFaults: async ({ baseURL }, use) => {
    const ledger = createNetworkFaultLedger(baseURL);
    await use(ledger);
    expect(ledger.missingRequiredFaults(), 'deliberately injected faults observed').toEqual([]);
  },
  page: async ({ page, networkFaults }, use) => {
    const browserErrors = [];
    const consoleErrors = [];

    await page.route('https://tile.openstreetmap.org/**', route => route.fulfill({
      status: 200,
      contentType: 'image/png',
      body: TILE_PNG,
    }));

    await page.addInitScript(() => {
      window.__makoloCspViolations = [];
      document.addEventListener('securitypolicyviolation', event => {
        window.__makoloCspViolations.push({
          blockedURI: event.blockedURI,
          directive: event.effectiveDirective,
          disposition: event.disposition,
        });
      });
    });

    page.on('pageerror', error => browserErrors.push(`pageerror: ${error.message}`));
    page.on('console', message => {
      if (message.type() !== 'error') return;
      const text = message.text();
      if (EXPECTED_DOCUMENT_STATUS_CONSOLE.test(text)) return;
      consoleErrors.push({ text, url: message.location().url });
    });
    page.on('response', response => {
      const url = response.url();
      if (response.status() >= 500) browserErrors.push(`HTTP ${response.status()}: ${url}`);
      if (response.status() === 404 && /\/static\//.test(url)) {
        browserErrors.push(`missing static asset: ${url}`);
      }
    });
    page.on('requestfailed', request => {
      const errorText = request.failure()?.errorText || '';
      networkFaults.observeRequestFailure({ method: request.method(), url: request.url(), error: errorText });
      if (!/\/static\//.test(request.url())) return;
      if (/NS_BINDING_ABORTED|net::ERR_ABORTED/.test(errorText)) return;
      browserErrors.push(`failed static request: ${request.url()} ${errorText}`);
    });

    await use(page);

    const cspViolations = await page.evaluate(() => window.__makoloCspViolations || []).catch(() => []);
    for (const message of consoleErrors) {
      if (!networkFaults.consumesConsoleError(message))
        browserErrors.push(`console.error: ${message.text} (${message.url})`);
    }
    expect(browserErrors, browserErrors.join('\n')).toEqual([]);
    expect(cspViolations, JSON.stringify(cspViolations, null, 2)).toEqual([]);
  },
});

export { expect } from '@playwright/test';
