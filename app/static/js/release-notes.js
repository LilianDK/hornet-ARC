/* Release notes: das (i) neben der Versionsnummer. */
import { $ } from "./dom.js";

export function initReleaseNotes() {
  const btn = $("btnRelNotes"), box = $("relNotes");
  const close = () => { box.hidden = true; btn.setAttribute("aria-expanded", "false"); };
  btn.addEventListener("click", async e => {
    e.stopPropagation();
    if (!box.hidden) return close();
    if (box.dataset.loaded !== Lang.current) {
      try { const r = await fetch(Lang.current === "en" ? "static/release-notes.en.html" : "static/release-notes.html", { cache: "no-store" }); box.innerHTML = r.ok ? await r.text() : "<p>Keine Release notes gefunden.</p>"; }
      catch { box.textContent = "Release notes konnten nicht geladen werden."; }
      box.dataset.loaded = Lang.current;
    }
    box.hidden = false; btn.setAttribute("aria-expanded", "true");
  });
  document.addEventListener("click", e => { if (!box.hidden && !box.contains(e.target)) close(); });
  document.addEventListener("keydown", e => { if (e.key === "Escape" && !box.hidden) { close(); btn.focus(); } });
}
