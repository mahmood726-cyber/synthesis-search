// The clock the pages read (run time, receipt time, "today"). Tests set it; the app uses the default.
const state = {
  now: () => new Date(),
  today: () => {
    const d = new Date(), p = (n, w = 2) => String(n).padStart(w, "0");
    return `${p(d.getFullYear(), 4)}-${p(d.getMonth() + 1)}-${p(d.getDate())}`; // local date, as date.today()
  },
};

/** Replace now() (a Date) and/or today() (a YYYY-MM-DD string). */
export function setClock({ now, today } = {}) {
  if (now) state.now = now;
  if (today) state.today = today;
}
export const now = () => state.now();
export const today = () => state.today();

const p2 = (n) => String(n).padStart(2, "0");
const ymd = (d) => `${String(d.getUTCFullYear()).padStart(4, "0")}-${p2(d.getUTCMonth() + 1)}-${p2(d.getUTCDate())}`;
/** strftime("%Y-%m-%d %H:%M UTC") of the current UTC time. */
export const stampMinutes = () => { const d = now(); return `${ymd(d)} ${p2(d.getUTCHours())}:${p2(d.getUTCMinutes())} UTC`; };
/** strftime("%Y-%m-%d %H:%M:%S") of the current UTC time. */
export const stampSeconds = () => { const d = now(); return `${ymd(d)} ${p2(d.getUTCHours())}:${p2(d.getUTCMinutes())}:${p2(d.getUTCSeconds())}`; };
