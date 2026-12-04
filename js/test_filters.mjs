import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import * as f from "./filters.js";
import { translation } from "./translation.js";
let bad = 0, total = 0;
const ok = (c, what) => { total++; if (!c) { bad++; console.log("FAIL", what); } };

// A publication type searched as MeSH finds nothing in PubMed; no filter line may translate that way.
import { PUBLICATION_TYPES } from "./pubmed.js";
for (const x of f.FILTERS) {
  translation(x.lines).forEach((row, i) => {
    const bare = x.lines[i].toLowerCase().replace(/^exp\s+/, "").replace(/\/\s*$/, "").replace(/\.pt\.?$/, "");
    if (PUBLICATION_TYPES.has(bare) && row.query) ok(!/\[(mh|majr)/.test(row.query), `${x.id} line ${i + 1}: ${bare} is a publication type, not a MeSH heading`);
  });
}
for (const x of f.FILTERS) {
  ok(createHash("sha256").update(x.lines.join("\n")).digest("hex") === x.sha256, `${x.id}: stored text matches its recorded hash`);
  ok(x.url.startsWith("https://") && x.source && x.retrieved && x.caveat, `${x.id}: provenance present`);
  // the checked-in copy of the source text is the same as the embedded lines
  const copy = readFileSync(new URL(`../data/filters/${x.id === "sign-sr-medline" ? "sign-systematic-reviews-medline" : x.id}.txt`, import.meta.url), "utf-8").trimEnd().split(/\r?\n/);
  ok(JSON.stringify(copy) === JSON.stringify(x.lines), `${x.id}: embedded lines equal data/filters copy`);
  const alone = translation(x.lines);
  ok(alone.every((r) => !r.refused && r.query), `${x.id}: every line translates`);
  for (const base of [["asthma.ti."], ["asthma.ti.", "wheeze.ti.", "1 or 2"]]) {
    const r = f.withFilter(base, x.id);
    ok(!r.error, "withFilter ok");
    const rows = translation(r.lines);
    ok(rows.every((q) => !q.refused), `${x.id}: combined strategy translates (${base.length} base lines)`);
    const baseQ = translation(base).at(-1).query, filterQ = alone.at(-1).query;
    const last = rows.at(-1).query;
    ok(last === `(${baseQ} AND ${filterQ})`, `${x.id}: final query holds both parts`);
    ok(r.lines.slice(0, base.length).join() === base.join(), "strategy lines untouched");
  }
}
ok(!!f.withFilter([], "cochrane-rct-sensmax").error, "no lines: refused");
ok(!!f.withFilter(["a.ti."], "nope").error, "unknown filter refused");
for (const [kind, a, b, want] of [["humans", 0, 0, "limit 1 to humans"], ["english", 0, 0, "limit 1 to english language"], ["years", 2016, 2024, 'limit 1 to yr="2016-2024"']]) {
  const r = f.withLimit(["asthma.ti."], kind, a, b);
  ok(r.lines && r.lines.at(-1) === want, `limit ${kind}`);
  ok(translation(r.lines).every((q) => !q.refused), `limit ${kind} translates`);
}
for (const [a, b] of [[2024, 2016], ["x", 2020], [1700, 2020], [2020, 2200], [2020.5, 2021]]) ok(!!f.withLimit(["a.ti."], "years", a, b).error, `bad years ${a}-${b}`);
console.log(`filters: ${total - bad}/${total} checks passed`); console.log(bad ? "FAILURES" : "ALL PASS");
process.exit(bad ? 1 : 0);
