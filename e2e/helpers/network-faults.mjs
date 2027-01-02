// Only deliberately induced, request-correlated failures may be excluded from
// the browser-console gate. No HTTP status, page error or CSP error is exempt.
export function createNetworkFaultLedger(baseURL) {
  const rules = [];
  const observed = [];
  return {
    expectOnce({ method, path, error, optional = false }) {
      const url = new URL(path, baseURL);
      if (url.origin !== new URL(baseURL).origin || !url.pathname.startsWith('/api/v1/'))
        throw new Error('Expected network fault must target an exact local API URL');
      if (!['net::ERR_FAILED', 'net::ERR_INTERNET_DISCONNECTED'].includes(error))
        throw new Error('Unsupported deliberate network fault');
      const rule = { method, url: url.href, error, optional, count: 0, active: true };
      rules.push(rule);
      return () => { rule.active = false; };
    },
    observeRequestFailure({ method, url, error }) {
      const rule = rules.find(row => row.active && row.count === 0 &&
        row.method === method && row.url === url && row.error === error);
      if (!rule) return false;
      rule.count++;
      observed.push({ url, error, consumed: false });
      return true;
    },
    consumesConsoleError({ text, url }) {
      const fault = observed.find(row => !row.consumed && row.url === url &&
        text === `Failed to load resource: ${row.error}`);
      if (!fault) return false;
      fault.consumed = true;
      return true;
    },
    missingRequiredFaults() {
      return rules.filter(row => !row.optional && row.count !== 1)
        .map(row => `${row.method} ${row.url} ${row.error}`);
    },
  };
}
