/* Zugriff auf die REST-API des hornet-ARC-Dienstes (api/, relativ zur Seite). */

const BASE = "api/referenzen";

async function request(method, url, body) {
  const r = await fetch(url, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok) {
    let message = r.statusText;
    try { message = JSON.stringify((await r.json()).detail); } catch {}
    throw new Error(message);
  }
  return r.status === 204 ? null : r.json();
}

const postJson = (url, body) => fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export const api = {
  health: () => request("GET", "api/health"),
  list: () => request("GET", BASE),
  create: (data) => request("POST", BASE, data),
  update: (id, data) => request("PUT", `${BASE}/${encodeURIComponent(id)}`, data),
  remove: (id) => request("DELETE", `${BASE}/${encodeURIComponent(id)}`),
  wordUrl: (id) => `${BASE}/${encodeURIComponent(id)}/steckbrief.docx`,
  // Folgende geben die rohe fetch-Antwort zurück, weil die Aufrufer Status und Inhalt selbst auswerten
  wordBulk: (ids) => postJson("api/steckbriefe.docx", { ids }),
  korrektur: (text) => postJson("api/korrektur", { text }),
  dokument: (dateiname, inhalt_base64) => postJson("api/dokument-auslesen", { dateiname, inhalt_base64 }),
  llmStatus: () => request("GET", "api/llm-status"),
  abteilungen: () => request("GET", "api/pflege/abteilungen"),
  umbenennen: (alt, neu) => postJson("api/pflege/abteilung-umbenennen", { alt, neu }),
};
