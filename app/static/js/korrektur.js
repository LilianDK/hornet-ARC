/* Live-Korrektur mit dem lokalen LLM (keine Public Cloud).
   Beim Tippen prüft das LLM nach einer kurzen Pause Tipp- und Rechtschreibfehler.
   Der Vorschlag erscheint unter dem Feld: Enter übernimmt ihn, Esc (oder Weitertippen) verwirft ihn. */
import { api } from "./api.js";
import { KORREKTUR_DELAY_MS } from "./config.js";
import { esc } from "./format.js";

const state = { el: null, box: null, text: null, timer: null, seq: 0, offUntil: 0 };

/** Zeigt im Formular einen Hinweis, wenn das LLM fehlt oder abgeschaltet ist. */
export async function llmCheck(hintEl) {
  try {
    const st = await api.llmStatus();
    let msg = "";
    if (!st.aktiv) msg = "Live-Korrektur und Dokument-Auslesen sind abgeschaltet (HORNET_LLM=0).";
    else if (!st.erreichbar) msg = `Live-Korrektur und Dokument-Auslesen aus: Das lokale LLM ist unter <code>${esc(st.url)}</code> nicht erreichbar. Bitte den LLM-Server (z. B. Ollama) starten oder <code>HORNET_LLM_URL</code> prüfen.`;
    else if (st.zugriff_verweigert) msg = `Live-Korrektur und Dokument-Auslesen aus: Der LLM-Server unter <code>${esc(st.url)}</code> verweigert den Zugriff. Bitte <code>HORNET_LLM_API_KEY</code> prüfen.`;
    else if (!st.modell_vorhanden) msg = `Live-Korrektur und Dokument-Auslesen aus: Das Modell <code>${esc(st.modell)}</code> fehlt auf dem LLM-Server. Bitte dort laden (Ollama: <code>ollama pull ${esc(st.modell)}</code>) oder <code>HORNET_LLM_MODEL</code> anpassen.`;
    hintEl.innerHTML = msg; hintEl.hidden = !msg;
    if (!msg) state.offUntil = 0;
  } catch { hintEl.hidden = true; }
}

/** Wortweiser Vergleich: zeigt nur die geänderten Wörter („teh → the“). */
function diffHtml(a, b) {
  const tokens = t => t.match(/\s+|[^\s]+/g) || [];
  const x = tokens(a), y = tokens(b);
  if (x.length * y.length > 250000) return "<ins>" + esc(b) + "</ins>";
  const n = x.length, m = y.length, L = Array.from({ length: n + 1 }, () => new Uint16Array(m + 1));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) L[i][j] = x[i] === y[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
  const out = []; let i = 0, j = 0, del = [], ins = [];
  const flush = () => {
    const d = del.join("").trim(), s = ins.join("").trim();
    if (d || s) out.push((d ? `<del>${esc(d)}</del>` : "") + (d && s ? " → " : "") + (s ? `<ins>${esc(s)}</ins>` : ""));
    del = []; ins = [];
  };
  while (i < n || j < m) {
    if (i < n && j < m && x[i] === y[j]) { flush(); i++; j++; }
    else if (j < m && (i === n || L[i][j + 1] >= L[i + 1][j])) ins.push(y[j++]);
    else del.push(x[i++]);
  }
  flush();
  return out.join(", ");
}

export function hideSuggestion() { if (state.box) state.box.remove(); state.box = null; state.el = null; state.text = null; }

function show(el, corrected) {
  hideSuggestion();
  const box = document.createElement("div");
  box.className = "fix"; box.setAttribute("role", "status");
  box.innerHTML = `Korrekturvorschlag: ${diffHtml(el.value, corrected)}<span class="keys"><kbd>Enter</kbd> übernehmen · <kbd>Esc</kbd> verwerfen</span>`;
  el.closest(".field").appendChild(box);
  Object.assign(state, { el, box, text: corrected });
}

async function check(el, hintEl) {
  const text = el.value, seq = ++state.seq;
  if (Date.now() < state.offUntil || text.trim().length < 3) return;
  try {
    const r = await api.korrektur(text);
    if (!r.ok) return;
    const d = await r.json();
    if (!d.verfuegbar) { state.offUntil = Date.now() + 20000; llmCheck(hintEl); return; }  // LLM antwortet nicht: kurz pausieren
    if (seq !== state.seq || el.value !== text || document.activeElement !== el) return;   // es wurde weitergetippt
    if (d.korrigiert) show(el, d.korrigiert);
  } catch {}
}

/** Schaltet die Live-Korrektur für die angegebenen Felder ein. */
export function initKorrektur(fields, hintEl) {
  fields.forEach(el => {
    el.setAttribute("spellcheck", "false");
    el.addEventListener("input", () => {
      hideSuggestion(); state.seq++; clearTimeout(state.timer);
      state.timer = setTimeout(() => check(el, hintEl), KORREKTUR_DELAY_MS);
    });
    el.addEventListener("blur", () => { clearTimeout(state.timer); setTimeout(() => { if (state.el === el) hideSuggestion(); }, 150); });
    el.addEventListener("keydown", e => {
      if (state.el !== el || !state.box) return;
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault(); e.stopPropagation();
        el.value = state.text; hideSuggestion();
        el.dispatchEvent(new Event("input", { bubbles: true })); clearTimeout(state.timer); state.seq++;
      } else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); hideSuggestion(); }
    });
  });
}
