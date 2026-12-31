/* hornet-ARC · Einstieg der Oberfläche: lädt die Referenzen und verbindet die einzelnen Teile. */
import { api } from "./api.js";
import { MOBILE_QUERY, REFRESH_MS } from "./config.js";
import { closePflege, initDatenpflege } from "./datenpflege.js";
import { $ } from "./dom.js";
import { fillYears } from "./filter.js";
import { closeForm, initFormular, openForm } from "./formular.js";
import { notice } from "./meldungen.js";
import { initMerkliste, pruneMarks } from "./merkliste.js";
import { initReleaseNotes } from "./release-notes.js";
import { initSteckbrief, renderDetail } from "./steckbrief.js";
import { initTabelle, renderList } from "./tabelle.js";
import { hasItem, select, state } from "./zustand.js";

function render() { renderList(); renderDetail(); }

/** Lädt alle Referenzen neu und zeichnet Tabelle und Steckbrief. */
async function refresh() {
  try {
    state.items = await api.list();
    notice("");
    pruneMarks(hasItem);
    if (!hasItem(state.selectedId)) state.selectedId = null;
    fillYears();
    render();
  } catch {
    notice("Die Referenzen konnten nicht geladen werden. Läuft der Dienst?", true);
  }
}

function openRow(id) {
  select(id); render();
  if (window.matchMedia(MOBILE_QUERY).matches) $("detail").scrollIntoView({ behavior: "smooth", block: "start" });
}

/** Panels schließen: Klick daneben oder Esc. */
function initPanels() {
  $("scrim").addEventListener("click", () => { if (!$("pflege").hidden) closePflege(); else closeForm(); });
  document.addEventListener("keydown", e => {
    if (e.key !== "Escape") return;
    if (!$("pflege").hidden) closePflege();
    if (!$("panel").hidden) closeForm();
  });
}

initTabelle({ onOpen: openRow });
initSteckbrief({ openForm, render, refresh });
initMerkliste({ onChange: render });
initFormular({ onSaved: refresh });
initDatenpflege({ onRenamed: refresh });
initPanels();
initReleaseNotes();

api.health().then(h => { if (h && h.version) $("appVersion").textContent = "v" + h.version; }).catch(() => {});
const slow = setTimeout(() => notice("Das Laden dauert ungewöhnlich lange …"), 10000);
refresh().finally(() => clearTimeout(slow));
setInterval(refresh, REFRESH_MS);
document.addEventListener("lang:change", () => { render(); refresh(); });  // Zahlen in der neuen Schreibweise, Texte in der neuen Sprache
window.addEventListener("focus", refresh);
