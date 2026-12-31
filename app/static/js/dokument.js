/* PDF oder Word hochladen: das lokale LLM liest das Dokument und füllt das Formular vor. */
import { api } from "./api.js";
import { MAX_UPLOAD_BYTES } from "./config.js";
import { $ } from "./dom.js";
import { state } from "./zustand.js";

let docBusy = false;
function dropMsg(text, kind) { const m = $("dropMsg"); m.textContent = text; m.className = "st" + (kind ? " " + kind : ""); }
const readBase64 = file => new Promise((res, rej) => {
  const r = new FileReader();
  r.onload = () => res(String(r.result).split(",")[1] || ""); r.onerror = rej; r.readAsDataURL(file);
});

async function readDocument(file, applyFields) {
  if (docBusy || !file) return;
  if (!/\.(pdf|docx)$/i.test(file.name)) return dropMsg("Bitte eine PDF- oder Word-Datei (.docx) wählen.", "err");
  if (file.size > MAX_UPLOAD_BYTES) return dropMsg("Die Datei ist größer als 20 MB.", "err");
  docBusy = true; $("drop").classList.add("busy");
  dropMsg(`„${file.name}“ wird ausgelesen … das kann bis zu einer Minute dauern.`);
  try {
    const r = await api.dokument(file.name, await readBase64(file), state.formLanguage);
    const d = await r.json().catch(() => ({}));
    if (!r.ok) return dropMsg(typeof d.detail === "string" ? d.detail : "Das Dokument konnte nicht ausgelesen werden.", "err");
    const n = applyFields(d.felder || {});
    dropMsg(n ? `${n} Felder aus „${file.name}“ vorausgefüllt. Bitte prüfen und dann speichern.` : "Im Dokument wurden keine passenden Angaben gefunden.", n ? "ok" : "err");
  } catch { dropMsg("Der Dienst ist nicht erreichbar.", "err"); }
  finally { docBusy = false; $("drop").classList.remove("busy"); }
}

export const clearUploadMessage = () => dropMsg("");

/** `applyFields(felder)` trägt die Werte ins Formular ein und gibt ihre Anzahl zurück. */
export function initDokument(applyFields) {
  const drop = $("drop");
  $("docFile").addEventListener("change", e => { readDocument(e.target.files[0], applyFields); e.target.value = ""; });
  ["dragenter", "dragover"].forEach(t => drop.addEventListener(t, e => { e.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach(t => drop.addEventListener(t, e => { e.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", e => readDocument(e.dataTransfer.files[0], applyFields));
}
