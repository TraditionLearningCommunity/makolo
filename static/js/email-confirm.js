(() => {
  const token = window.location.hash.slice(1);
  const field = document.getElementById("email-confirm-token");
  const button = document.getElementById("email-confirm-button");
  if (!field || !button) return;
  if (!/^[A-Za-z0-9_-]{43}$/.test(token)) {
    document.getElementById("email-confirm-missing").hidden = false;
    return;
  }
  field.value = token;
  window.history.replaceState(null, "", window.location.pathname);
  button.disabled = false;
})();
