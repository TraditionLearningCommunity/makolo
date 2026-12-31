/* Now continuation: the server establishes scope, coverage and exhaustion. */
(() => {
  "use strict";
  const footer = document.getElementById("now-infinite");
  const stream = document.getElementById("now-stream");
  const status = document.getElementById("now-infinite-status");
  if (!footer || !stream || !status || footer.dataset.autoloadBound === "1") return;
  footer.dataset.autoloadBound = "1";
  const root = document.getElementById("now-n2-layout");
  const button = footer.querySelector("[data-now-continue]");
  let loading = false;
  let failed = false;
  let accessLost = false;
  let restartRequired = false;
  let emptyWindows = 0;
  let observer;
  const visited = new Set();

  const more = () => footer.dataset.state === "more" && !!footer.dataset.nextToken;
  const near = () => footer.getBoundingClientRect().top < window.innerHeight + 500;
  function present() {
    if (button) {
      button.hidden = (!more() && !restartRequired) || loading;
      button.textContent = restartRequired ? "Actualiser Maintenant" : failed ? "Réessayer" : "Afficher la suite";
    }
    if (loading) status.textContent = "Chargement…";
    else if (restartRequired) status.textContent = "Votre situation doit être actualisée.";
    else if (accessLost) status.textContent = "Ce contexte n’est plus accessible.";
    else if (failed) status.textContent = "La suite n’a pas pu être chargée.";
    else if (footer.dataset.state === "end" && footer.dataset.coverage === "complete") {
      status.textContent = stream.children.length ? "Vous avez tout vu." : "";
    } else if (!more()) status.textContent = footer.dataset.incompleteLabel || "Certaines informations restent à vérifier.";
    else status.textContent = "";
    root?.dispatchEvent(new Event("now:coverage"));
  }
  async function loadMore(manual = false) {
    const token = footer.dataset.nextToken || "";
    if (loading || !more() || (!manual && (failed || emptyWindows >= 3))) return;
    if (manual) { failed = false; emptyWindows = 0; }
    loading = true;
    present();
    try {
      // Preserve the selected Space responsibility and all route context.
      const url = new URL(window.location.href);
      url.hash = "";
      url.searchParams.set("continuation", token);
      const response = await fetch(url.toString(), {
        credentials: "same-origin", cache: "no-store",
        headers: {"X-Requested-With": "XMLHttpRequest", Accept: "text/html"},
      });
      if ([400, 401, 403, 404].includes(response.status) || response.redirected) {
        // The current viewer/context could not be revalidated. Do not keep
        // presenting previously retrieved collective or personal material.
        stream.replaceChildren();
        const closer = root?.querySelector("#now-n2-close");
        closer?.click();
        const image = root?.querySelector("#now-image-dialog");
        if (image?.open) image.close();
        root?.querySelector("[data-now-tools]")?.setAttribute("hidden", "");
        footer.dataset.state = "end";
        footer.dataset.coverage = "unknown";
        footer.dataset.nextToken = "";
        restartRequired = response.status === 400;
        accessLost = !restartRequired;
        observer?.disconnect();
        return;
      }
      if (!response.ok) throw new Error("Now unavailable");
      const fragment = new DOMParser().parseFromString(await response.text(), "text/html");
      const batch = fragment.querySelector("[data-now-batch]");
      const state = batch?.dataset.continuationState;
      const next = batch?.dataset.nextToken || "";
      const coverage = batch?.dataset.coverage;
      const startedAt = batch?.dataset.traversalStart || "";
      if (!batch || !["more", "end"].includes(state) ||
          !["partial", "complete", "unknown"].includes(coverage) ||
          (state === "more" && (!next || next === token || visited.has(next))) ||
          (state === "more" && coverage === "complete") ||
          (footer.dataset.traversalStart && startedAt !== footer.dataset.traversalStart) ||
          (coverage === "complete" && !startedAt)) {
        throw new Error("Invalid Now continuation");
      }
      const existing = new Map(Array.from(stream.querySelectorAll("[data-now-identity]"),
        item => [item.dataset.nowIdentity, item]));
      let inserted = 0;
      for (const item of Array.from(batch.children)) {
        const id = item.dataset.nowIdentity;
        if (!id) continue;
        const previous = existing.get(id);
        if (previous) {
          // Never create a second instance or displace the currently focused control.
          if (!previous.contains(document.activeElement) && previous.outerHTML !== item.outerHTML)
            previous.replaceWith(item);
          continue;
        }
        stream.appendChild(item);
        existing.set(id, item);
        inserted += 1;
      }
      visited.add(token);
      footer.dataset.state = state;
      footer.dataset.nextToken = next;
      footer.dataset.coverage = coverage;
      footer.dataset.traversalStart = startedAt;
      emptyWindows = inserted === 0 ? emptyWindows + 1 : 0;
      if (state === "end") observer?.disconnect();
    } catch (_) {
      failed = true;
    } finally {
      loading = false;
      present();
      // A legitimately empty window may still have more owner candidates.
      // Limit consecutive automatic empty scans; an explicit link remains available.
      if (!failed && more() && emptyWindows < 3 && near())
        requestAnimationFrame(() => void loadMore());
    }
  }

  button?.addEventListener("click", () => {
    if (restartRequired) {
      const url = new URL(window.location.href);
      url.searchParams.delete("continuation");
      window.location.replace(url.href);
    } else void loadMore(true);
  });
  present();
  if (!more()) return;
  if ("IntersectionObserver" in window) {
    observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) void loadMore();
    }, {rootMargin: "500px 0px"});
    observer.observe(footer);
  } else {
    window.addEventListener("scroll", () => { if (near()) void loadMore(); }, {passive: true});
  }
  if (near()) void loadMore();
})();
