/* hornet-ARC · Oberfläche: Tabelle, Steckbrief, Formular, Merkliste, Datenpflege. */
import { api } from "./api.js";
import {
  FILTERS, KEIN_KRITIS, KLASSIFIZIERUNGEN, KRITIS, MAX_UPLOAD_BYTES, MOBILE_QUERY, PAGE_SIZE, REFRESH_MS,
  STANDARD_KLASSIFIZIERUNG, STORAGE, TABLE_COLUMNS, THEMEN,
} from "./config.js";
import {
  DATE_RE, endOf, esc, fmtDuration, fmtRange, fmtVol, isApprox, months, newBadge, plural, startOf, yearSpan,
} from "./format.js";
import { hideSuggestion, initKorrektur, llmCheck } from "./korrektur.js";

const $ = (id) => document.getElementById(id);
const $$ = (sel) => [...document.querySelectorAll(sel)];

// ---------- Zustand ----------
let items = [];            // alle Referenzen vom Server
let selectedId = null;     // Referenz im Steckbrief
let editingId = null;      // Referenz im Formular (null = neu)
let confirmDelete = false; // Löschen-Rückfrage sichtbar
let page = 1;
let sortKey = "von", sortDir = -1;

// ---------- Browser-Speicher ----------
const store = {
  get(key, fallback) { try { const v = localStorage.getItem(key); return v == null ? fallback : JSON.parse(v); } catch { return fallback; } },
  getText(key) { try { return localStorage.getItem(key) || ""; } catch { return ""; } },
  set(key, value) { try { localStorage.setItem(key, typeof value === "string" ? value : JSON.stringify(value)); } catch {} },
};
{ const s = store.get(STORAGE.sort, null); if (s) { sortKey = s.k; sortDir = s.d; } }

// ---------- Meldungen ----------
function toast(msg) {
  const t = $("toast"); t.textContent = msg; t.hidden = false;
  clearTimeout(toast.timer); toast.timer = setTimeout(() => t.hidden = true, 2600);
}
function notice(msg, isError) {
  const n = $("notice");
  if (!msg) { n.hidden = true; return; }
  n.className = "notice" + (isError ? " err" : ""); n.textContent = msg; n.hidden = false;
}
const SAVE_FAILED = "Speichern fehlgeschlagen. Bitte noch einmal versuchen.";

// ---------- Auswahllisten aus config.js befüllen ----------
const options = (values, selected) => values.map(v => `<option${v === selected ? " selected" : ""}>${esc(v)}</option>`).join("");
const filterOptions = values => values.map(v => `<option>${esc(v)}</option>`).join("");
/** Filter-Optionen zeigen „Sektor: Energie“ usw. (wird nach dem Befüllen gesetzt, der Wert bleibt „Energie“). */
function prefixFilterOptions() {
  Object.entries(FILTERS).forEach(([id, prefix]) => [...$(id).options].forEach(o => {
    if (o.value && !o.dataset.p) { o.value = o.value; o.textContent = prefix + o.value; o.dataset.p = 1; }
  }));
}
function fillStaticLists() {
  $("fKritis").insertAdjacentHTML("beforeend", filterOptions(KRITIS));
  $("fThema").insertAdjacentHTML("beforeend", filterOptions(THEMEN));
  $("fKlass").insertAdjacentHTML("beforeend", filterOptions(KLASSIFIZIERUNGEN));
  $("f_kritis").innerHTML = options(KRITIS, KEIN_KRITIS);
  $("f_klassifizierung").innerHTML = options(KLASSIFIZIERUNGEN, STANDARD_KLASSIFIZIERUNG);
  $("f_themen").innerHTML = THEMEN.map(t =>
    `<label class="check"><input type="checkbox" name="thema" value="${esc(t)}"> ${esc(t)}</label>`).join("");
}
/** Jahresauswahl der Zeitraum-Filter aus den vorhandenen Referenzen. */
function fillYears() {
  const years = new Set(), now = new Date().getFullYear();
  items.forEach(r => { const [a, b] = yearSpan(r); if (a) for (let y = a; y <= Math.min(b || a, now + 5); y++) years.add(y); });
  const list = [...years].sort((x, y) => y - x);
  ["fVon", "fBis"].forEach(id => {
    const el = $(id), cur = el.value;
    el.innerHTML = el.options[0].outerHTML + filterOptions(list);
    if (cur && list.includes(Number(cur))) el.value = cur;
  });
  prefixFilterOptions();
}

// ---------- Merkliste (im Browser gespeichert) ----------
let marks = new Set(store.get(STORAGE.marks, []));
function saveMarks() { store.set(STORAGE.marks, [...marks]); updMarkButtons(); }
function updMarkButtons() {
  const n = marks.size;
  $("btnBulk").textContent = `★ Gemerkte herunterladen (${n})`;
  $("btnBulk").hidden = !n; $("btnMarkClear").hidden = !n;
}
function setMarks(ids, on) { ids.forEach(id => on ? marks.add(id) : marks.delete(id)); saveMarks(); renderList(); renderDetail(); }
async function downloadMarked() {
  const ids = [...marks]; if (!ids.length) return;
  $("btnBulk").disabled = true;
  try {
    const r = await api.wordBulk(ids);
    if (!r.ok) { toast("Download nicht möglich"); return; }
    const m = /filename\*=UTF-8''([^;]+)/.exec(r.headers.get("Content-Disposition") || "");
    saveBlob(await r.blob(), m ? decodeURIComponent(m[1]) : "hornet-arc-steckbriefe.docx");
    toast(`${ids.length} ${plural(ids.length, "Steckbrief", "Steckbriefe")} heruntergeladen`);
  } catch { toast("Der Dienst ist nicht erreichbar."); }
  finally { $("btnBulk").disabled = false; }
}
function saveBlob(blob, filename) {
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = filename;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}

// ---------- Suche, Filter, Sortierung ----------
const FILTER_IDS = ["q", ...Object.keys(FILTERS)];
const CLS_ORDER = Object.fromEntries(KLASSIFIZIERUNGEN.map((k, i) => [k, i]));
const kritisOf = r => r.kritis || KEIN_KRITIS;
const klasseOf = r => r.klassifizierung || STANDARD_KLASSIFIZIERUNG;
const filterActive = () => FILTER_IDS.some(id => $(id).value.trim());

const byText = k => (a, b) => (a[k] || "").localeCompare(b[k] || "", "de");
const COMPARE = {
  refnr: byText("refnr"), name: byText("name"), kunde: byText("kunde"),
  kritis: (a, b) => kritisOf(a).localeCompare(kritisOf(b), "de"),
  von: (a, b) => (a.von || "").localeCompare(b.von || ""),
  // nach Euro-Wert; Referenzen nur mit PT kommen danach, sortiert nach PT
  vol: (a, b) => (a.volumenEUR != null) !== (b.volumenEUR != null) ? (a.volumenEUR != null ? 1 : -1)
    : a.volumenEUR != null ? a.volumenEUR - b.volumenEUR : (a.volumenPT || 0) - (b.volumenPT || 0),
  cls: (a, b) => (CLS_ORDER[klasseOf(a)] ?? 1) - (CLS_ORDER[klasseOf(b)] ?? 1),
};

function filtered() {
  const q = $("q").value.trim().toLowerCase();
  const fk = $("fKritis").value, ft = $("fThema").value, fc = $("fKlass").value;
  const fv = Number($("fVon").value) || null, fb = Number($("fBis").value) || null;
  const arr = items.filter(r => {
    if (fk && kritisOf(r) !== fk) return false;
    if (ft && !(r.themen || []).includes(ft)) return false;
    if (fc && klasseOf(r) !== fc) return false;
    if (fv || fb) {
      const [a, b] = yearSpan(r);
      if (a == null || (fv && b < fv) || (fb && a > fb)) return false;
    }
    if (!q) return true;
    const hay = [r.refnr, r.name, r.kunde, r.beschreibung, r.situation, r.herausforderungen, r.loesung, r.sonstiges,
      r.abteilung, r.kritis, (r.themen || []).join(" "), fmtRange(r)].join(" ").toLowerCase();
    return q.split(/\s+/).every(t => hay.includes(t));
  });
  const cmp = COMPARE[sortKey] || COMPARE.name;
  return arr.sort((a, b) => sortDir * cmp(a, b) || (a.refnr || "").localeCompare(b.refnr || ""));
}
function sortBy(k) {
  if (sortKey === k) sortDir = -sortDir;
  else { sortKey = k; sortDir = (k === "von" || k === "vol") ? -1 : 1; }
  store.set(STORAGE.sort, { k: sortKey, d: sortDir });
  renderList();
}

// ---------- Tabelle ----------
function tableHead(allMarked) {
  return TABLE_COLUMNS.map(([c, title, k]) => {
    if (c === "c-mark") return `<th class="c-mark"><input type="checkbox" data-markpage ${allMarked ? "checked" : ""} aria-label="Alle Referenzen dieser Seite merken" title="Alle auf dieser Seite merken"></th>`;
    const on = k === sortKey;
    return `<th class="${c}" data-sort="${k}" aria-sort="${on ? (sortDir > 0 ? "ascending" : "descending") : "none"}" tabindex="0">${title}<span class="ar">${on ? (sortDir > 0 ? "▲" : "▼") : ""}</span></th>`;
  }).join("");
}
function tableRow(r) {
  const cls = klasseOf(r), themen = r.themen || [];
  return `<tr data-id="${esc(r.id)}" tabindex="0" aria-selected="${r.id === selectedId}">
    <td class="c-mark"><input type="checkbox" data-mark="${esc(r.id)}" ${marks.has(r.id) ? "checked" : ""} aria-label="${esc(r.name)} merken" title="Merken"></td>
    <td class="c-id">${esc(r.refnr || "")}</td>
    <td class="c-name"><span class="t">${esc(r.name)}${newBadge(r)}</span>${themen.length ? `<span class="th">${themen.map(esc).join(" | ")}</span>` : ""}</td>
    <td class="c-kunde">${esc(r.kunde)}</td>
    <td class="c-sek">${esc(kritisOf(r))}</td>
    <td class="c-zeit">${esc(fmtRange(r))}</td>
    <td class="c-vol">${esc(fmtVol(r))}</td>
    <td class="c-cls"><span class="cls" data-cls="${esc(cls)}">${esc(cls)}</span></td>
  </tr>`;
}
function renderList() {
  const arr = filtered(), list = $("list");
  Object.keys(FILTERS).forEach(id => $(id).classList.toggle("on", !!$(id).value));
  $("btnReset").hidden = !filterActive();
  $("main").classList.toggle("split", items.some(x => x.id === selectedId));
  $("count").innerHTML = !items.length ? "" : filterActive()
    ? `<b>${arr.length}</b> von ${items.length} Referenzen`
    : `<b>${items.length}</b> ${plural(items.length, "Referenz", "Referenzen")}`;
  const pages = Math.max(1, Math.ceil(arr.length / PAGE_SIZE));
  page = Math.min(Math.max(1, page), pages);
  renderPager(arr.length, pages);
  if (!items.length) { list.innerHTML = '<div class="empty-list">Noch keine Referenzen. Mit „+ Neue Referenz“ legen Sie die erste an.</div>'; return; }
  if (!arr.length) { list.innerHTML = '<div class="empty-list">Keine Referenz passt zu Suche und Filtern.</div>'; return; }
  const rows = arr.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  list.innerHTML = `<table class="rt"><thead><tr>${tableHead(rows.every(r => marks.has(r.id)))}</tr></thead><tbody>${rows.map(tableRow).join("")}</tbody></table>`;
}
function renderPager(n, pages) {
  const pg = $("pager");
  if (pages <= 1) { pg.hidden = true; pg.innerHTML = ""; return; }
  pg.hidden = false;
  const nums = [];
  for (let i = 1; i <= pages; i++) {
    if (i === 1 || i === pages || Math.abs(i - page) <= 1) nums.push(i);
    else if (nums[nums.length - 1] !== "…") nums.push("…");
  }
  pg.innerHTML = `<span>${(page - 1) * PAGE_SIZE + 1}–${Math.min(page * PAGE_SIZE, n)} von ${n}</span>
    <button class="btn" type="button" data-page="${page - 1}" ${page === 1 ? "disabled" : ""} aria-label="Vorherige Seite">‹</button>
    ${nums.map(x => x === "…" ? '<span class="gap">…</span>' : `<button class="btn" type="button" data-page="${x}" ${x === page ? 'aria-current="page"' : ""}>${x}</button>`).join("")}
    <button class="btn" type="button" data-page="${page + 1}" ${page === pages ? "disabled" : ""} aria-label="Nächste Seite">›</button>`;
}

// ---------- Steckbrief ----------
const EMPTY_TEXT = "Hier erscheint der Steckbrief einer Referenz mit Zeitraum, Volumen, Ausgangssituation, Herausforderungen und Lösung. Legen Sie mit „Neue Referenz“ den ersten Eintrag an.";
const SECTIONS = [["Projektbeschreibung", "beschreibung"], ["Ausgangssituation des Kunden", "situation"],
  ["Herausforderungen", "herausforderungen"], ["Lösung", "loesung"], ["Sonstiges", "sonstiges"]];

function labelsHtml(r) {
  return `<span class="labels"><span class="lab kritis" title="KRITIS-Sektor">${esc(kritisOf(r))}</span>${(r.themen || []).map(t => `<span class="lab">${esc(t)}</span>`).join("")}</span>`;
}
function sectionHtml(title, text) {
  const has = text && String(text).trim();
  return `<div class="sec${has ? "" : " na"}"><h3>${esc(title)}</h3><p>${has ? esc(text) : "Keine Angabe"}</p></div>`;
}
const fact = (k, v) => `<div class="fact"><span class="k">${k}</span><span class="v">${v}</span></div>`;

function renderDetail() {
  const d = $("detail"), r = items.find(x => x.id === selectedId);
  if (!r) {
    d.innerHTML = `<div class="placeholder"><strong>${items.length ? "Referenz auswählen" : "Noch keine Referenz ausgewählt"}</strong>
      <span>${items.length ? "Wählen Sie links eine Referenz, um den Steckbrief zu sehen." : EMPTY_TEXT}</span>
      ${items.length ? "" : '<button class="btn primary" type="button" data-act="new">+ Neue Referenz</button>'}</div>`;
    return;
  }
  const cls = klasseOf(r), marked = marks.has(r.id);
  const upd = r.updatedAt ? new Date(r.updatedAt).toLocaleString("de-DE", { dateStyle: "medium", timeStyle: "short" }) : "";
  d.innerHTML = `
    <button class="btn ghost closer" type="button" data-act="close" aria-label="Steckbrief schließen" title="Schließen">✕</button>
    <div class="head">
      <div><span class="rid">${esc(r.refnr || "")}</span><h2>${esc(r.name)}${newBadge(r)}</h2><div class="client">${esc(r.kunde)}</div>${labelsHtml(r)}</div>
      <div class="actions">
        <button class="btn" type="button" data-act="mark" aria-pressed="${marked}">${marked ? "★ Gemerkt" : "☆ Merken"}</button>
        <a class="btn" href="${api.wordUrl(r.id)}" download>Als Word herunterladen</a>
        <button class="btn" type="button" data-act="edit">Bearbeiten</button><button class="btn danger" type="button" data-act="del">Löschen</button>
      </div>
    </div>
    ${confirmDelete ? `<div class="confirm"><span>„${esc(r.name)}“ endgültig löschen?</span><button class="btn danger solid" type="button" data-act="del-yes">Ja, löschen</button><button class="btn" type="button" data-act="del-no">Abbrechen</button></div>` : ""}
    <div class="facts">
      ${fact("Zeitraum", esc(fmtRange(r)))}
      ${fact("Dauer", esc(fmtDuration(months(r), isApprox(r)) || "–"))}
      ${fact("Volumen", esc(fmtVol(r)))}
      ${fact("Klassifizierung", `<span class="cls" data-cls="${esc(cls)}">${esc(cls)}</span>`)}
    </div>
    ${SECTIONS.map(([title, key]) => sectionHtml(title, r[key])).join("")}
    ${/^https?:\/\//i.test(r.sharepoint || "") ? `<div class="splink"><a href="${esc(r.sharepoint)}" target="_blank" rel="noopener noreferrer">↗ Im SharePoint öffnen</a></div>` : ""}
    <div class="meta">${r.abteilung ? `Informationsquelle: <strong>${esc(r.abteilung)}</strong>` : "Informationsquelle: nicht angegeben"}${upd ? ` · Zuletzt geändert am ${esc(upd)}` : ""}</div>`;
}

function render() { renderList(); renderDetail(); }

function openRow(id) {
  selectedId = id; confirmDelete = false; render();
  if (window.matchMedia(MOBILE_QUERY).matches) $("detail").scrollIntoView({ behavior: "smooth", block: "start" });
}

// ---------- Formular ----------
const TEXT_FIELDS = ["name", "kunde", "von", "bis", "beschreibung", "situation", "herausforderungen", "loesung", "sonstiges", "abteilung", "sharepoint"];
const KORREKTUR_FIELDS = ["name", "kunde", "beschreibung", "situation", "herausforderungen", "loesung", "sonstiges"];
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

function openForm(r) {
  editingId = r ? r.id : null;
  $("panelTitle").textContent = r ? "Referenz bearbeiten" : "Neue Referenz";
  TEXT_FIELDS.forEach(k => $("f_" + k).value = r ? (r[k] || "") : "");
  $("f_volPT").value = r && r.volumenPT != null ? r.volumenPT : "";
  $("f_volEUR").value = r && r.volumenEUR != null ? r.volumenEUR : "";
  $("f_laufend").checked = !!(r && r.laufend);
  $("f_bis").disabled = $("f_laufend").checked;
  $("f_klassifizierung").value = (r && r.klassifizierung) || STANDARD_KLASSIFIZIERUNG;
  $("f_kritis").value = (r && r.kritis) || KEIN_KRITIS;
  setThemen(r ? r.themen || [] : []);
  $("abtList").innerHTML = [...new Set(items.map(x => x.abteilung).filter(Boolean))].sort().map(a => `<option value="${esc(a)}">`).join("");
  clearErrors();
  $("formMsg").textContent = "";
  dropMsg("");
  $$("#form .group").forEach(g => setGroup(g, true));
  llmCheck($("llmHint"));
  updCounter();
  $("scrim").hidden = false; $("panel").hidden = false;
  if (!r) $("f_abteilung").value = store.getText(STORAGE.quelle);  // zuletzt verwendete Informationsquelle
  // Fokus: bei neuer Referenz ohne vorausgefüllte Quelle auf die Quelle, sonst auf den Projektnamen
  setTimeout(() => (!r && !$("f_abteilung").value ? $("f_abteilung") : $("f_name")).focus(), 30);
}
function closeForm() { hideSuggestion(); $("scrim").hidden = true; $("panel").hidden = true; editingId = null; }

function markErr(key, msg) {
  const f = document.querySelector(`.field[data-f="${key}"]`);
  f.classList.add("invalid");
  setGroup(f.closest(".group"), true);  // ein zugeklappter Abschnitt öffnet sich, wenn dort etwas fehlt
  const e = document.createElement("span"); e.className = "err"; e.textContent = msg; f.appendChild(e);
}
function validate(v) {
  clearErrors();
  const errors = [];
  const err = (key, msg) => errors.push([key, msg]);
  if (!v.name) err("name", "Bitte einen Projektnamen angeben.");
  if (!v.kunde) err("kunde", "Bitte den Auftraggeber angeben.");
  if (!v.abteilung) err("abteilung", "Bitte die Informationsquelle angeben (Abteilungskürzel).");
  if (!v.von) err("zeitraum", "Bitte den Start angeben (JJJJ-MM oder JJJJ).");
  else if (!DATE_RE.test(v.von)) err("zeitraum", "Start bitte als JJJJ-MM oder JJJJ angeben, z. B. 2024-03 oder 2024.");
  else if (!v.laufend && !v.bis) err("zeitraum", "Bitte das Ende angeben oder „Projekt läuft noch“ wählen.");
  else if (!v.laufend && !DATE_RE.test(v.bis)) err("zeitraum", "Ende bitte als JJJJ-MM oder JJJJ angeben, z. B. 2025-06 oder 2025.");
  else if (!v.laufend && endOf(v.bis) < startOf(v.von)) err("zeitraum", "Das Ende liegt vor dem Start.");
  if (v.volumenPT == null && v.volumenEUR == null) err("volumen", "Bitte ein Volumen in PT oder EUR angeben (oder beides).");
  else if ([v.volumenPT, v.volumenEUR].some(x => x != null && (isNaN(x) || x < 0))) err("volumen", "Bitte das Volumen als positive Zahl angeben.");
  if (!v.beschreibung) err("beschreibung", "Bitte eine kurze Projektbeschreibung angeben.");
  if (!v.sharepoint) err("sharepoint", "Bitte den Link zum SharePoint angeben.");
  else if (!/^https?:\/\/\S+$/i.test(v.sharepoint)) err("sharepoint", "Bitte einen vollständigen Link angeben, der mit https:// beginnt.");
  errors.forEach(([k, m]) => markErr(k, m));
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
      await api.update(editingId, v);
      selectedId = editingId;
      toast("Änderungen gespeichert");
    } else {
      selectedId = (await api.create(v)).id;
      toast("Referenz angelegt");
    }
    closeForm();
    await refresh();
  } catch { $("formMsg").textContent = SAVE_FAILED; }
  finally { $("btnSave").disabled = false; }
}

// ---------- Dokument hochladen: lokales LLM füllt die Felder vor ----------
let docBusy = false;
function dropMsg(text, kind) { const m = $("dropMsg"); m.textContent = text; m.className = "st" + (kind ? " " + kind : ""); }
const readBase64 = file => new Promise((res, rej) => {
  const r = new FileReader();
  r.onload = () => res(String(r.result).split(",")[1] || ""); r.onerror = rej; r.readAsDataURL(file);
});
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
async function readDocument(file) {
  if (docBusy || !file) return;
  if (!/\.(pdf|docx)$/i.test(file.name)) return dropMsg("Bitte eine PDF- oder Word-Datei (.docx) wählen.", "err");
  if (file.size > MAX_UPLOAD_BYTES) return dropMsg("Die Datei ist größer als 20 MB.", "err");
  docBusy = true; $("drop").classList.add("busy");
  dropMsg(`„${file.name}“ wird ausgelesen … das kann bis zu einer Minute dauern.`);
  try {
    const r = await api.dokument(file.name, await readBase64(file));
    const d = await r.json().catch(() => ({}));
    if (!r.ok) return dropMsg(typeof d.detail === "string" ? d.detail : "Das Dokument konnte nicht ausgelesen werden.", "err");
    const n = applyDocumentFields(d.felder || {});
    dropMsg(n ? `${n} Felder aus „${file.name}“ vorausgefüllt. Bitte prüfen und dann speichern.` : "Im Dokument wurden keine passenden Angaben gefunden.", n ? "ok" : "err");
  } catch { dropMsg("Der Dienst ist nicht erreichbar.", "err"); }
  finally { docBusy = false; $("drop").classList.remove("busy"); }
}

// ---------- Datenpflege: Abteilungskürzel umbenennen ----------
async function loadAbteilungen() {
  const box = $("abtTable");
  try {
    const rows = await api.abteilungen();
    box.innerHTML = rows.length ? `<table class="pt"><thead><tr><th>Kürzel</th><th>Referenzen</th><th>Neues Kürzel</th><th></th></tr></thead><tbody>${rows.map(r =>
      `<tr><td>${r.kuerzel ? esc(r.kuerzel) : '<em class="hint">ohne Kürzel</em>'}</td><td>${r.anzahl}</td>
       <td><input type="text" maxlength="40" data-alt="${esc(r.kuerzel)}" aria-label="Neues Kürzel für ${esc(r.kuerzel || "ohne Kürzel")}" placeholder="neues Kürzel"></td>
       <td><button class="btn" type="button" data-rename="${esc(r.kuerzel)}">Umbenennen</button></td></tr>`).join("")}</tbody></table>`
      : '<p class="hint">Noch keine Referenzen.</p>';
  } catch { box.innerHTML = '<p class="hint">Der Dienst ist nicht erreichbar.</p>'; }
}
function openPflege() { $("pflegeMsg").textContent = ""; $("scrim").hidden = false; $("pflege").hidden = false; loadAbteilungen(); }
function closePflege() { $("pflege").hidden = true; if ($("panel").hidden) $("scrim").hidden = true; }
async function renameAbteilung(alt) {
  const inp = $$("#abtTable input[data-alt]").find(i => i.dataset.alt === alt);
  const neu = (inp?.value || "").trim();
  if (!neu) { $("pflegeMsg").textContent = "Bitte ein neues Kürzel eingeben."; inp?.focus(); return; }
  const r = await api.umbenennen(alt, neu);
  if (!r.ok) { $("pflegeMsg").textContent = "Umbenennen nicht möglich."; return; }
  const d = await r.json();
  $("pflegeMsg").textContent = `„${alt || "ohne Kürzel"}“ → „${neu}“ in ${d.geaendert} ${plural(d.geaendert, "Referenz", "Referenzen")} geändert.`;
  loadAbteilungen(); refresh();
}

// ---------- Release notes: das (i) neben der Version ----------
function initReleaseNotes() {
  const btn = $("btnRelNotes"), box = $("relNotes");
  const close = () => { box.hidden = true; btn.setAttribute("aria-expanded", "false"); };
  btn.addEventListener("click", async e => {
    e.stopPropagation();
    if (!box.hidden) return close();
    if (!box.dataset.loaded) {
      try { const r = await fetch("/static/release-notes.html", { cache: "no-store" }); box.innerHTML = r.ok ? await r.text() : "<p>Keine Release notes gefunden.</p>"; }
      catch { box.textContent = "Release notes konnten nicht geladen werden."; }
      box.dataset.loaded = "1";
    }
    box.hidden = false; btn.setAttribute("aria-expanded", "true");
  });
  document.addEventListener("click", e => { if (!box.hidden && !box.contains(e.target)) close(); });
  document.addEventListener("keydown", e => { if (e.key === "Escape" && !box.hidden) { close(); btn.focus(); } });
}

// ---------- Ereignisse ----------
function bindEvents() {
  // Tabelle
  $("list").addEventListener("change", e => {
    const m = e.target.closest("[data-mark]");
    if (m) return setMarks([m.dataset.mark], m.checked);
    if (e.target.matches("[data-markpage]")) setMarks($$("#list [data-mark]").map(x => x.dataset.mark), e.target.checked);
  });
  $("list").addEventListener("click", e => {
    if (e.target.closest("input")) return;
    const th = e.target.closest("th[data-sort]"); if (th) return sortBy(th.dataset.sort);
    const tr = e.target.closest("tr[data-id]"); if (tr) openRow(tr.dataset.id);
  });
  $("list").addEventListener("keydown", e => {
    if ((e.key !== "Enter" && e.key !== " ") || e.target.matches("input")) return;
    const th = e.target.closest("th[data-sort]"); if (th) { e.preventDefault(); return sortBy(th.dataset.sort); }
    const tr = e.target.closest("tr[data-id]"); if (tr) { e.preventDefault(); openRow(tr.dataset.id); }
  });
  $("pager").addEventListener("click", e => {
    const b = e.target.closest("[data-page]"); if (!b || b.disabled) return;
    page = Number(b.dataset.page); renderList(); $("list").scrollIntoView({ block: "nearest" });
  });

  // Suche und Filter
  FILTER_IDS.forEach(id => $(id).addEventListener("input", () => { page = 1; renderList(); }));
  $("btnReset").addEventListener("click", () => { FILTER_IDS.forEach(id => $(id).value = ""); page = 1; renderList(); });

  // Merkliste
  $("btnBulk").addEventListener("click", downloadMarked);
  $("btnMarkClear").addEventListener("click", () => { marks.clear(); saveMarks(); render(); });

  // Steckbrief
  $("detail").addEventListener("click", async e => {
    const act = e.target.closest("[data-act]")?.dataset.act; if (!act) return;
    const r = items.find(x => x.id === selectedId);
    if (act === "close") { selectedId = null; confirmDelete = false; render(); }
    else if (act === "new") openForm(null);
    else if (act === "edit" && r) openForm(r);
    else if (act === "mark" && r) setMarks([r.id], !marks.has(r.id));
    else if (act === "del") { confirmDelete = true; renderDetail(); }
    else if (act === "del-no") { confirmDelete = false; renderDetail(); }
    else if (act === "del-yes" && r) {
      try { await api.remove(r.id); selectedId = null; confirmDelete = false; toast("Referenz gelöscht"); await refresh(); }
      catch { notice(SAVE_FAILED, true); }
    }
  });

  // Formular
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

  // Dokument hochladen
  $("docFile").addEventListener("change", e => { readDocument(e.target.files[0]); e.target.value = ""; });
  ["dragenter", "dragover"].forEach(t => $("drop").addEventListener(t, e => { e.preventDefault(); $("drop").classList.add("over"); }));
  ["dragleave", "drop"].forEach(t => $("drop").addEventListener(t, e => { e.preventDefault(); $("drop").classList.remove("over"); }));
  $("drop").addEventListener("drop", e => readDocument(e.dataTransfer.files[0]));

  // Datenpflege
  $("btnPflege").addEventListener("click", openPflege);
  $("btnPflegeClose").addEventListener("click", closePflege);
  $("btnPflegeDone").addEventListener("click", closePflege);
  $("abtTable").addEventListener("click", e => { const b = e.target.closest("[data-rename]"); if (b) renameAbteilung(b.dataset.rename); });
  $("abtTable").addEventListener("keydown", e => {
    if (e.key === "Enter" && e.target.matches("input[data-alt]")) { e.preventDefault(); e.target.closest("tr").querySelector("[data-rename]").click(); }
  });

  // Panels schließen: Klick daneben oder Esc
  $("scrim").addEventListener("click", () => { if (!$("pflege").hidden) closePflege(); else closeForm(); });
  document.addEventListener("keydown", e => {
    if (e.key !== "Escape") return;
    if (!$("pflege").hidden) closePflege();
    if (!$("panel").hidden) closeForm();
  });
}

// ---------- Daten laden ----------
async function refresh() {
  try {
    items = await api.list();
    notice("");
    // gemerkte Referenzen, die es nicht mehr gibt, aus der Merkliste nehmen
    if ([...marks].some(id => !items.some(x => x.id === id))) { marks = new Set([...marks].filter(id => items.some(x => x.id === id))); saveMarks(); }
    else updMarkButtons();
    if (selectedId && !items.some(x => x.id === selectedId)) selectedId = null;
    fillYears();
    render();
  } catch {
    notice("Die Referenzen konnten nicht geladen werden. Läuft der Dienst?", true);
  }
}

function init() {
  fillStaticLists();
  bindEvents();
  initReleaseNotes();
  api.health().then(h => { if (h && h.version) $("appVersion").textContent = "v" + h.version; }).catch(() => {});
  const slow = setTimeout(() => notice("Das Laden dauert ungewöhnlich lange …"), 10000);
  refresh().finally(() => clearTimeout(slow));
  setInterval(refresh, REFRESH_MS);
  window.addEventListener("focus", refresh);
}
init();
