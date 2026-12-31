/* Formular „Neue Referenz“ / „Referenz bearbeiten“. */
import { api } from "./api.js";
import { KEIN_KRITIS, KLASSIFIZIERUNGEN, KRITIS, STANDARD_KLASSIFIZIERUNG, STORAGE, THEMEN } from "./config.js";
import { clearUploadMessage, initDokument } from "./dokument.js";
import { $, $$ } from "./dom.js";
import { esc } from "./format.js";
import { hideSuggestion, initKorrektur, llmCheck } from "./korrektur.js";
import { SAVE_FAILED, toast } from "./meldungen.js";
import { findErrors } from "./pruefung.js";
import { store } from "./speicher.js";
import { state } from "./zustand.js";

let editingId = null;  // Referenz im Formular (null = neu)
let opened = {}, language = "de";  // Texte beim Öffnen und ihre Sprache: Umschalten ändert ein offenes Formular nicht
let onSaved = async () => {};

const TEXT_FIELDS = ["name", "kunde", "von", "bis", "beschreibung", "situation", "herausforderungen", "loesung", "sonstiges", "abteilung", "sharepoint"];
const KORREKTUR_FIELDS = ["name", "kunde", "beschreibung", "situation", "herausforderungen", "loesung", "sonstiges"];
const TRANSLATED = ["beschreibung", "situation", "herausforderungen", "loesung", "sonstiges"];  // wie FELDER in app/uebersetzung.py
const themaBoxes = () => $$('input[name="thema"]');
const setThemen = list => themaBoxes().forEach(c => c.checked = list.includes(c.value));
function setLaufend(on) { $("f_laufend").checked = on; $("f_bis").disabled = on; if (on) $("f_bis").value = ""; }
function setGroup(g, open) {
  if (!g) return;
  g.classList.toggle("collapsed", !open);
  g.querySelector(".gt-toggle")?.setAttribute("aria-expanded", String(open));
}
function clearErrors() { $$(".field.invalid").forEach(f => { f.classList.remove("invalid"); f.querySelector(".err")?.remove(); }); }
function updCounter() { $("c_beschreibung").textContent = $("f_beschreibung").value.length + " / 1500 Zeichen"; }

export function openForm(r) {
  editingId = r ? r.id : null;
  $("panelTitle").textContent = r ? "Referenz bearbeiten" : "Neue Referenz";
  TEXT_FIELDS.forEach(k => $("f_" + k).value = r ? (r[k] || "") : "");
  language = Lang.current;
  opened = Object.fromEntries(TRANSLATED.map(k => [k, $("f_" + k).value.trim()]));
  $("langHint").textContent = language === "en"
    ? "Die Texte dieses Formulars sind englisch. Was Sie ändern, wird ins Deutsche übersetzt und ersetzt dort die bisherige Fassung."
    : "Die Texte dieses Formulars sind deutsch. Was Sie ändern, wird ins Englische übersetzt und ersetzt dort die bisherige Fassung.";
  $("f_volPT").value = r && r.volumenPT != null ? r.volumenPT : "";
  $("f_volEUR").value = r && r.volumenEUR != null ? r.volumenEUR : "";
  setLaufend(!!(r && r.laufend));
  $("f_klassifizierung").value = (r && r.klassifizierung) || STANDARD_KLASSIFIZIERUNG;
  $("f_kritis").value = (r && r.kritis) || KEIN_KRITIS;
  setThemen(r ? r.themen || [] : []);
  $("abtList").innerHTML = [...new Set(state.items.map(x => x.abteilung).filter(Boolean))].sort().map(a => `<option value="${esc(a)}">`).join("");
  clearErrors();
  $("formMsg").textContent = "";
  clearUploadMessage();
  $$("#form .group").forEach(g => setGroup(g, true));
  llmCheck($("llmHint"));
  updCounter();
  $("scrim").hidden = false; $("panel").hidden = false;
  if (!r) $("f_abteilung").value = store.getText(STORAGE.quelle);  // zuletzt verwendete Informationsquelle
  // Fokus: bei neuer Referenz ohne vorausgefüllte Quelle auf die Quelle, sonst auf den Projektnamen
  setTimeout(() => (!r && !$("f_abteilung").value ? $("f_abteilung") : $("f_name")).focus(), 30);
}
export function closeForm() { hideSuggestion(); $("scrim").hidden = true; $("panel").hidden = true; editingId = null; }

function markErr(key, msg) {
  const f = document.querySelector(`.field[data-f="${key}"]`);
  f.classList.add("invalid");
  setGroup(f.closest(".group"), true);  // ein zugeklappter Abschnitt öffnet sich, wenn dort etwas fehlt
  const e = document.createElement("span"); e.className = "err"; e.textContent = msg; f.appendChild(e);
}
function validate(v) {
  clearErrors();
  const errors = findErrors(v);
  errors.forEach(([key, msg]) => markErr(key, msg));
  return !errors.length;
}
function formValues() {
  const v = {};
  TEXT_FIELDS.forEach(k => v[k] = $("f_" + k).value.trim());
  v.laufend = $("f_laufend").checked;
  if (v.laufend) v.bis = "";
  const num = id => $(id).value.trim() === "" ? null : Number($(id).value);
  v.volumenPT = num("f_volPT");
  v.volumenEUR = num("f_volEUR");
  v.klassifizierung = $("f_klassifizierung").value || STANDARD_KLASSIFIZIERUNG;
  v.kritis = $("f_kritis").value || KEIN_KRITIS;
  v.themen = themaBoxes().filter(c => c.checked).map(c => c.value);
  return v;
}
async function save(ev) {
  ev.preventDefault();
  const v = formValues();
  if (!validate(v)) {
    $("formMsg").textContent = "Bitte die markierten Felder ausfüllen.";
    document.querySelector(".field.invalid input, .field.invalid textarea")?.focus();
    return;
  }
  store.set(STORAGE.quelle, v.abteilung);
  $("btnSave").disabled = true; $("formMsg").textContent = "Wird gespeichert …";
  try {
    if (editingId) {
      v.geaendert = TRANSLATED.filter(k => v[k] !== opened[k]);
      await api.update(editingId, v, language);
      state.selectedId = editingId;
      toast("Änderungen gespeichert");
    } else {
      state.selectedId = (await api.create(v, language)).id;
      toast("Referenz angelegt");
    }
    closeForm();
    await onSaved();
  } catch { $("formMsg").textContent = SAVE_FAILED; }
  finally { $("btnSave").disabled = false; }
}

/** Übernimmt die vom LLM vorgeschlagenen Werte und gibt zurück, wie viele Felder es waren. */
function applyDocumentFields(f) {
  let n = 0;
  TEXT_FIELDS.forEach(k => { if (f[k]) { $("f_" + k).value = f[k]; n++; } });
  if (f.volumenPT != null) { $("f_volPT").value = f.volumenPT; n++; }
  if (f.volumenEUR != null) { $("f_volEUR").value = f.volumenEUR; n++; }
  if (f.kritis) { $("f_kritis").value = f.kritis; n++; }
  if (Array.isArray(f.themen) && f.themen.length) { setThemen(f.themen); n++; }
  setLaufend(!!f.laufend);
  updCounter();
  return n;
}

const options = (values, selected) => values.map(v => `<option${v === selected ? " selected" : ""}>${esc(v)}</option>`).join("");

/** `onSaved()` wird nach dem Speichern aufgerufen und lädt die Liste neu. */
export function initFormular(callbacks) {
  onSaved = callbacks.onSaved;
  $("f_kritis").innerHTML = options(KRITIS, KEIN_KRITIS);
  $("f_klassifizierung").innerHTML = options(KLASSIFIZIERUNGEN, STANDARD_KLASSIFIZIERUNG);
  $("f_themen").innerHTML = THEMEN.map(t =>
    `<label class="check"><input type="checkbox" name="thema" value="${esc(t)}"> ${esc(t)}</label>`).join("");

  $("btnNew").addEventListener("click", () => openForm(null));
  $("btnClose").addEventListener("click", closeForm);
  $("btnCancel").addEventListener("click", closeForm);
  $("form").addEventListener("submit", save);
  $("form").addEventListener("click", e => {
    const t = e.target.closest(".gt-toggle"); if (!t) return;
    const g = t.closest(".group"); setGroup(g, g.classList.contains("collapsed"));
  });
  $("f_laufend").addEventListener("change", e => setLaufend(e.target.checked));
  $("f_beschreibung").addEventListener("input", updCounter);
  initKorrektur(KORREKTUR_FIELDS.map(k => $("f_" + k)), $("llmHint"));
  initDokument(applyDocumentFields);
}
