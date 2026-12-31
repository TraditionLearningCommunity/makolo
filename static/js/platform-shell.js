/* Preserve one accessible navigation and account disclosure; no data persisted. */
(() => {
  const compact = window.matchMedia("(max-width: 800px)");
  const disclosures = document.querySelectorAll(".platform-disclosure");
  if (!disclosures.length) return;
  const refresh = () => disclosures.forEach(el => { el.open = !compact.matches; });
  refresh();
  compact.addEventListener("change", refresh);
})();
