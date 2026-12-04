// "Keep my work": the strategy and the known PMIDs, saved in this browser only if the user asks. Ovid keeps a
// search history until you sign out and PubMed for eight hours; this keeps one draft until the user clears it.
// Every storage call can fail (private windows, blocked storage), so nothing here may throw.

export const KEY = "allsearch-draft";
export const MAX_CHARS = 200_000;

/** Save {strategy, known}. Returns true when it was stored. */
export function saveDraft(storage, strategy, known) {
  try {
    const s = String(strategy ?? ""), k = String(known ?? "");
    if (s.length + k.length > MAX_CHARS) return false;
    if (!s.trim() && !k.trim()) { storage.removeItem(KEY); return true; }
    storage.setItem(KEY, JSON.stringify({ v: 1, strategy: s, known: k, saved: new Date().toISOString() }));
    return true;
  } catch { return false; }
}

/** The saved {strategy, known, saved}, or null (nothing saved, damaged, or storage unavailable). */
export function loadDraft(storage) {
  try {
    const raw = storage.getItem(KEY);
    if (!raw) return null;
    const d = JSON.parse(raw);
    if (!d || d.v !== 1 || typeof d.strategy !== "string" || typeof d.known !== "string") return null;
    return { strategy: d.strategy, known: d.known, saved: typeof d.saved === "string" ? d.saved : "" };
  } catch { return null; }
}

/** Forget the saved draft. */
export function clearDraft(storage) {
  try { storage.removeItem(KEY); return true; } catch { return false; }
}
