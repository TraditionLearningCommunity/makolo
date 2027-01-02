/* Presentation-only search and image reader shared by Profile and Space.
 * No business ranking, persistence of private content, or cross-context cache. */
(() => {
  "use strict";
  const root = document.getElementById("now-n2-layout");
  const stream = document.getElementById("now-stream");
  if (!root) return;
  const tools = root.querySelector("[data-now-tools]");
  if (tools && stream) {
    const search = tools.querySelector("[data-now-search]");
    const response = tools.querySelector('[data-now-filter="response"]');
    const timing = tools.querySelector('[data-now-filter="timing"]');
    const status = tools.querySelector("[data-now-filter-status]");
    const labels = {act:"Agir", prepare:"Préparer", decide:"Décider", understand:"Comprendre",
      wait:"Attendre", waiting:"Attendre", monitor:"Suivre"};
    const normalize = value => value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase();
    const entries = () => Array.from(stream.querySelectorAll("[data-now-identity]"));
    // Keep private search text only in this document; browser back restoration may retain it.
    const selectedResponse = response.dataset.nowSelected || "";
    const selectedTiming = timing.dataset.nowSelected || "";
    const filters = {response: Object.hasOwn(labels, selectedResponse) ? selectedResponse : "",
      timing: ["Échéance dépassée", "Aujourd’hui"].includes(selectedTiming) ? selectedTiming : ""};
    function options(select, values, label, desired) {
      const selected = desired ?? select.value;
      select.replaceChildren(new Option("Toutes", ""));
      [...new Set([...values, selected])].filter(Boolean).forEach(value => select.add(new Option(label(value), value)));
      if ([...select.options].some(option => option.value === selected)) select.value = selected;
    }
    function apply(save = false, rebuild = false) {
      const all = entries();
      if (rebuild) {
        options(response, all.map(el => el.dataset.nowResponse).filter(value => labels[value]), value => labels[value], filters.response);
        options(timing, all.map(el => el.dataset.nowTiming), value => value, filters.timing);
      }
      const entered = search.value.trim().replace(/\s+/g, " ");
      const query = entered === search.dataset.nowQuery ? "" : normalize(entered);
      let count = 0;
      for (const item of all) {
        const body = Array.from(item.querySelectorAll("[data-now-search-text], .mk-now-unit__depth, figcaption"))
          .map(el => el.textContent).join(" ") + " " +
          (item.querySelector("template[data-now-focus]")?.content?.textContent || "");
        const match = (!query || normalize(body).includes(query)) &&
          (!response.value || item.dataset.nowResponse === response.value) &&
          (!timing.value || item.dataset.nowTiming === timing.value);
        item.hidden = !match;
        if (match) count++;
      }
      const active = Boolean(query || response.value || timing.value);
      const footer = document.getElementById("now-infinite");
      const more = !footer || footer.dataset.state !== "end" || footer.dataset.coverage !== "complete";
      status.hidden = !active || count > 0;
      status.textContent = status.hidden ? "" : more
        ? "Aucune situation trouvée parmi celles affichées pour le moment."
        : "Aucune situation ne correspond à votre recherche.";
      if (save) {
        filters.query = search.value; filters.response = response.value; filters.timing = timing.value;
      }
    }
    tools.hidden = false;
    tools.querySelectorAll("[data-now-local-filter]").forEach(el => { el.hidden = false; });
    apply(false, true);
    tools.addEventListener("input", () => apply(true));
    tools.addEventListener("change", event => {
      if (event.target.name === "category" && tools.requestSubmit) tools.requestSubmit();
      else apply(true);
    });
    new MutationObserver(() => apply(false, true)).observe(stream, {childList:true});
    root.addEventListener("now:coverage", () => apply(false, true));
  }

  const dialog = document.getElementById("now-image-dialog");
  if (!dialog || typeof dialog.showModal !== "function") return;
  const image = dialog.querySelector("[data-now-image-full]");
  const title = document.getElementById("now-image-title");
  const zoom = dialog.querySelector("[data-now-image-zoom]");
  let source;
  root.addEventListener("click", event => {
    const anchor = event.target.closest("a[data-now-image]");
    if (!anchor || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0) return;
    const url = new URL(anchor.href, location.origin);
    if (url.origin !== location.origin) return;
    event.preventDefault();
    source = anchor;
    const label = anchor.querySelector("img")?.alt || "Image";
    title.textContent = label;
    image.alt = label;
    image.src = url.href;
    zoom.setAttribute("aria-pressed", "false");
    dialog.showModal();
  });
  dialog.querySelector("[data-now-image-close]").addEventListener("click", () => dialog.close());
  zoom.addEventListener("click", () => zoom.setAttribute("aria-pressed", String(zoom.getAttribute("aria-pressed") !== "true")));
  dialog.addEventListener("close", () => {
    image.removeAttribute("src");
    if (source?.isConnected) source.focus({preventScroll:true});
    source = null;
  });
})();
