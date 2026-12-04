// Runs the oracle's cases through dist/bundle.js (what the HTML page ships), not the modules.
// Build it first: python scripts/build_html.py
import { readFileSync } from "node:fs";
import vm from "node:vm";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const code = readFileSync(join(here, "..", "dist", "bundle.js"), "utf-8");
const ctx = { console, TextEncoder, TextDecoder, URLSearchParams, setTimeout, clearTimeout, structuredClone };
vm.createContext(ctx);
vm.runInContext(code + "\nglobalThis.__m = __m;", ctx);
const m = ctx.__m;
const golden = JSON.parse(readFileSync(join(here, "golden", "golden2.json"), "utf-8"));
const first = JSON.parse(readFileSync(join(here, "golden", "golden.json"), "utf-8"));
// Pin the clock to the day the oracle was recorded (pages print the date).
m.clock.setClock({ now: () => new Date(golden.clock.now), today: () => golden.clock.today });

let bad = 0, total = 0;
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const miss = (what, label) => { bad++; if (bad <= 10) console.log("MISMATCH", what, label); };

// Page-level: translate flow for every typed text.
golden.views.texts.forEach((e, i) => { total++; if (!same(e.translate, m.app_api.translateView(e.text))) miss("translate", `#${i}`); });
// Views: the translation page for every strategy of the views oracle.
golden.views.strategies?.forEach?.((e, i) => { total++; if (e.translation_view.ok !== undefined && e.translation_view.ok !== m.views.translationView(e.lines)) miss("translation_view", `#${i}`); });
// Stage 1: parse and translation for the whole corpus.
first.strategies.forEach((s, i) => {
  total++;
  const rows = m.translation.translation(s.lines);
  const got = rows.map((r) => ({ number: r.number, query: r.query, refused: r.refused,
    notes: r.notes.map((n) => [n.line, n.effect, n.text, n.dropped]) }));
  if (!same(got, s.rows)) miss("translation", `#${i}`);
});
console.log(`bundle: ${total - bad}/${total} matched`);
console.log(bad ? "MISMATCHES" : "ALL MATCH");
process.exit(bad ? 1 : 0);
