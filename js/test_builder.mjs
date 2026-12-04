// The line editor: removing a line must never change what the remaining lines search.
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import * as b from "./builder.js";
import * as ovid from "./ovid.js";
import { translation } from "./translation.js";

const here = dirname(fileURLToPath(import.meta.url));
const first = JSON.parse(readFileSync(join(here, "golden", "golden.json"), "utf-8"));
let bad = 0, total = 0, removed = 0, kept = 0;
const fail = (what) => { bad++; if (bad <= 12) console.log("FAIL", what); };

for (const [i, s] of first.strategies.entries()) {
  if (!s.rows || s.lines.length < 3 || s.lines.length > 80) continue;
  if (s.parsed.some((l) => l.error)) continue;
  const rows = translation(s.lines);
  for (const n of b.removable(s.lines)) {
    if (n === s.lines.length) continue;
    total++;
    const r = b.removeLine(s.lines, n);
    if (r.error) { fail(`#${i} remove ${n}: ${r.error}`); continue; }
    removed++;
    const after = translation(r.lines);
    const qBefore = rows[rows.length - 1].query, qAfter = after[after.length - 1].query;
    if (qBefore !== qAfter) { fail(`#${i} remove ${n}: final query changed`); continue; }
    // every surviving line keeps its own query
    for (let k = 0; k < r.lines.length; k++) {
      const was = rows[k + (k + 1 >= n ? 1 : 0)];
      if (was.query !== after[k].query && !(was.query.match(/\d/) && false)) {
        // lines that refer to others carry the referred lines' text, which is unchanged: so equal.
        fail(`#${i} remove ${n}: line ${k + 1} query changed`); break;
      }
    }
  }
  // a line that a later line uses is refused
  for (let n = 1; n < s.lines.length; n++) {
    if (!b.removable(s.lines).includes(n)) { kept++; const r = b.removeLine(s.lines, n); total++; if (!r.error) fail(`#${i} removed used line ${n}`); }
  }
}

// Insert an unused line anywhere, renumbering the lines after it; removing it must give back the
// original lines, and the final query must be the original's.
let inserted = 0;
for (const [i, s] of first.strategies.entries()) {
  if (!s.rows || s.lines.length < 2 || s.lines.length > 60 || s.parsed.some((l) => l.error)) continue;
  // Inserting inside a range (or/1-3) changes what the range means, and typed numbers are not stripped here.
  if (s.lines.some((t) => /\d+\s*-\s*\d+/.test(t) || /^\s*\d+[.)]\s/.test(t))) continue;
  for (const p of [1, Math.ceil(s.lines.length / 2), s.lines.length]) {
    const hasRef = ovid.parse(s.lines).map((l) => ovid.walk(l.node).some((n) => n instanceof ovid.Ref));
    const shifted = s.lines.map((t, k) => (k + 1 >= p && hasRef[k] ? b.renumberText(t, (x) => (x >= p ? x + 1 : x)) : t));
    const grown = [...shifted.slice(0, p - 1), "zzzunused.ti.", ...shifted.slice(p - 1)];
    total++; inserted++;
    const r = b.removeLine(grown, p);
    if (r.error) { fail(`#${i} insert ${p}: ${r.error}`); continue; }
    if (JSON.stringify(r.lines) !== JSON.stringify(s.lines)) { fail(`#${i} insert ${p}: lines differ after removal`); continue; }
    const q1 = translation(grown).at(-1).query, q0 = translation(s.lines).at(-1).query;
    if (q1 !== q0) fail(`#${i} insert ${p}: query differs`);
  }
}
// Combining writes plain Ovid that the parser reads back as the same join.
const lines = ["asthma.ti.", "wheeze.ti.", "cough.ti."];
const eq = (a, c, what) => { total++; if (JSON.stringify(a) !== JSON.stringify(c)) fail(what + " " + JSON.stringify(a) + " vs " + JSON.stringify(c)); };
eq(b.combineText([1, 2], "or").text, "1 or 2", "or");
eq(b.combineText([3, 1, 2], "and").text, "1 and 2 and 3", "and");
eq(b.combineText([2, 1], "not").text, "2 not 1", "not order kept");
eq(!!b.combineText([1], "or").error, true, "one line");
eq(!!b.combineText([1, 2, 3], "not").error, true, "not three");
for (const op of ["and", "or"]) {
  const r = b.addCombined(lines, [1, 2, 3], op);
  const parsed = ovid.parse(r.lines);
  const refs = ovid.walk(parsed[3].node).filter((n) => n instanceof ovid.Ref).map((n) => n.line);
  eq(refs, [1, 2, 3], "refs " + op);
}
eq(!!b.addLine(lines, "  ").error, true, "empty line");
eq(!!b.addLine(lines, "a\nb").error, true, "two lines");
eq(b.addLine(lines, " x.ti. ").lines.at(-1), "x.ti.", "trimmed");
// a quoted number and an adjacency distance are not line numbers
const odd = ["asthma.ti.", '"2 or 3".ti.', "wheeze adj3 cough.ti.", "1 or 3"];
const o = b.removeLine(odd, 2);
eq(o.lines && o.lines[1], "wheeze adj3 cough.ti.", "adj kept");
eq(o.lines && o.lines[2], "1 or 2", "renumbered");

// Colouring never changes the text: every corpus line comes back exactly from its tokens.
let coloured = 0;
for (const s of first.strategies) for (const t of s.lines) {
  for (const joins of [false, true]) { total++; coloured++; if (b.highlight(t, joins).map((x) => x.text).join("") !== t) fail("highlight changed " + JSON.stringify(t).slice(0, 80)); }
}
const kinds = (t, j) => b.highlight(t, j).filter((x) => x.kind !== "plain").map((x) => x.kind + ":" + x.text);
eq(kinds("exp Asthma/", false), ["heading:exp", "heading:/"], "exp heading");
eq(kinds("asthma*.ti,ab.", false), ["tag:.ti,ab."], "field tag");
eq(kinds("1 or 2", true), ["ref:1", "op:or", "ref:2"], "join line");
eq(kinds("2020.yr.", false), ["tag:.yr."], "year is not a ref");
eq(kinds("wheeze adj3 cough.ti.", false), ["op:adj3", "tag:.ti."], "adjacency");
console.log(`builder: ${total - bad}/${total} checks passed (${removed} removals, ${inserted} insert-then-remove, ${coloured} colourings, ${kept} refusals)`);
console.log(bad ? "FAILURES" : "ALL PASS");
process.exit(bad ? 1 : 0);
