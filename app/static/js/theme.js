/* Hell/Dunkel-Umschaltung.
   Wird im <head> geladen, damit die Seite gleich im richtigen Farbschema erscheint.
   Ohne gespeicherte Wahl gilt die Systemeinstellung (und folgt ihr auch live).
   Die Wahl wird im Browser gespeichert (localStorage "ref-theme"). */
(function () {
  const KEY = "ref-theme";
  const root = document.documentElement;
  const systemDark = window.matchMedia("(prefers-color-scheme: dark)");

  function storedChoice() {
    try { const t = localStorage.getItem(KEY); return t === "light" || t === "dark" ? t : null; } catch { return null; }
  }
  function apply() { root.dataset.theme = storedChoice() || (systemDark.matches ? "dark" : "light"); }
  const isDark = () => root.dataset.theme === "dark";

  function paintButton() {
    const btn = document.getElementById("btnTheme");
    if (!btn) return;
    btn.textContent = isDark() ? "☀ Hell" : "☾ Dunkel";
    btn.title = isDark() ? "Zu hellem Modus wechseln" : "Zu dunklem Modus wechseln";
  }
  function toggle() {
    const next = isDark() ? "light" : "dark";
    try { localStorage.setItem(KEY, next); } catch {}
    root.dataset.theme = next;
    paintButton();
  }

  apply();
  systemDark.addEventListener("change", () => { apply(); paintButton(); });
  document.addEventListener("DOMContentLoaded", () => {
    paintButton();
    document.getElementById("btnTheme")?.addEventListener("click", toggle);
  });
})();
