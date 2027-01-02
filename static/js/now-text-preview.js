/* Read a bounded, currently authorized Journey document on demand. */
(() => {
  "use strict";
  const root = document.querySelector('[data-mk-surface="now"]');
  if (!root) return;
  const pending = new WeakMap();
  const allowed = /^\/api\/v1\/me\/now\/media\/journey-artifacts\/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\/\?view=text$/i;
  const maximum = 512 * 1024;
  root.addEventListener("toggle", async (event) => {
    const disclosure = event.target;
    if (!(disclosure instanceof HTMLDetailsElement) ||
        !disclosure.matches("details[data-now-text-preview]")) return;
    const output = disclosure.querySelector("[data-now-text-output]");
    const status = disclosure.querySelector("[data-now-text-status]");
    if (!output || !status) return;
    pending.get(disclosure)?.abort();
    if (!disclosure.open) {
      pending.delete(disclosure);
      output.textContent = "";
      output.hidden = true;
      status.textContent = "";
      return;
    }
    const url = disclosure.dataset.nowTextPreview || "";
    if (!allowed.test(url)) return;
    const controller = new AbortController();
    pending.set(disclosure, controller);
    output.textContent = "";
    output.hidden = true;
    status.textContent = "Lecture en cours…";
    try {
      const response = await fetch(url, {
        credentials: "same-origin", cache: "no-store", redirect: "error",
        signal: controller.signal, headers: {Accept: "*/*"},
      });
      if (!response.ok || !(response.headers.get("content-type") || "").startsWith("text/plain")) {
        throw new Error("Document indisponible");
      }
      const content = await response.text();
      if (content.length > maximum) throw new Error("Document trop volumineux");
      if (!controller.signal.aborted && disclosure.open && disclosure.isConnected) {
        // Uploaded text is data, never HTML, and is not persisted by this reader.
        output.textContent = content || "Ce document ne contient pas de texte.";
        output.hidden = false;
        status.textContent = "";
      }
    } catch (_) {
      if (!controller.signal.aborted && disclosure.open && disclosure.isConnected) {
        status.textContent = "Ce texte n’est pas disponible actuellement.";
      }
    } finally {
      if (pending.get(disclosure) === controller) pending.delete(disclosure);
    }
  }, true);
})();
