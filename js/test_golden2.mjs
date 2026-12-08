// Stage 2 oracles (js/golden/golden2.json, from scripts/make_golden2.py):
//   1. views and stats: what the Python pages and calculations returned;
//   2. record and replay: every scenario is run against the replies the Python client was
//      given, and must make the same requests in the same order, wait the same times, and
//      produce equal results and string-identical HTML.
// Exit code 1 on any mismatch.
import { readFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { setClock } from "./clock.js";
import * as eutils from "./eutils.js";
import * as exportMod from "./export.js";
import * as headings from "./headings.js";
import * as lint from "./lint.js";
import * as ovid from "./ovid.js";
import * as report from "./report.js";
import * as stats from "./stats.js";
import * as views from "./views.js";
import * as xray from "./xray.js";
import * as app from "./app_api.js";
import * as inputs from "./inputs.js";
import { ValueError } from "./errors.js";
import { cmpCodePoints } from "./pystr.js";
import { StrategyError } from "./ovid.js";
import { Untranslatable } from "./pubmed.js";

const here = dirname(fileURLToPath(import.meta.url));
const golden = JSON.parse(readFileSync(process.argv[2] || join(here, "golden", "golden2.json"), "utf-8"));
const clockNow = new Date(golden.clock.now);
setClock({ now: () => clockNow, today: () => golden.clock.today });

// ---- comparison ----------------------------------------------------------------------------
const TOLERANCE = 1e-12; // relative; only for non-integer numbers (libm differs in the last bit)
let tolerated = 0;

function norm(v) {
  if (v === undefined || v === null) return null;
  if (v instanceof Map) { const o = {}; for (const [k, x] of v) o[k] = norm(x); return o; }
  if (v instanceof Set) return [...v].sort(cmpCodePoints).map(norm);
  if (Array.isArray(v)) return v.map(norm);
  if (typeof v === "object") { const o = {}; for (const k of Object.keys(v)) o[k] = norm(v[k]); return o; }
  return v;
}

function eq(a, b) {
  if (a === b) return true;
  if (typeof a === "number" && typeof b === "number") {
    if (Number.isInteger(a) && Number.isInteger(b)) return false;
    const ok = Math.abs(a - b) <= TOLERANCE * Math.max(Math.abs(a), Math.abs(b));
    if (ok) tolerated++;
    return ok;
  }
  if (typeof a !== typeof b || a === null || b === null || typeof a !== "object") return false;
  if (Array.isArray(a) !== Array.isArray(b)) return false;
  if (Array.isArray(a)) return a.length === b.length && a.every((x, i) => eq(x, b[i]));
  const ka = Object.keys(a), kb = Object.keys(b);
  return ka.length === kb.length && ka.every((k) => k in b && eq(a[k], b[k]));
}

const short = (v, n = 300) => { const s = String(JSON.stringify(v)); return s.length > n ? s.slice(0, n) + "..." : s; };

function strDiff(a, b) {
  let i = 0;
  while (i < a.length && i < b.length && a[i] === b[i]) i++;
  const win = (s) => JSON.stringify(s.slice(Math.max(0, i - 60), i + 100));
  return `strings differ at ${i} (lengths ${a.length} vs ${b.length}): expected ...${win(a)} got ...${win(b)}`;
}

function diff(a, b, path = "") {
  if (eq(a, b)) return null;
  if (typeof a === "string" && typeof b === "string") return `${path}: ${strDiff(a, b)}`;
  if (a && b && typeof a === "object" && typeof b === "object" && Array.isArray(a) === Array.isArray(b)) {
    for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) {
      const d = diff(a[k], b[k], `${path}/${k}`);
      if (d) return d;
    }
  }
  return `${path}: expected ${short(a)} got ${short(b)}`;
}

const stages = {};
function record(stage, ok, label, detail) {
  const s = (stages[stage] ||= { total: 0, ok: 0, bad: [] });
  s.total++;
  if (ok) s.ok++; else s.bad.push(`${label}\n      ${detail}`);
}
function check(stage, label, expected, got) {
  const d = diff(expected, norm(got));
  record(stage, d === null, label, d);
}

// Python's exception class names for what the port throws.
function typeName(e) {
  if (e instanceof ValueError) return e instanceof exportMod.ExportError ? "ExportError" : "ValueError";
  if (e instanceof StrategyError) return "StrategyError";
  if (e instanceof Untranslatable) return "Untranslatable";
  if (e instanceof eutils.BudgetExhausted) return "BudgetExhausted";
  if (e instanceof eutils.PubMedError) return "PubMedError";
  if (e?.constructor === Error) return "ValueError"; // inputs.js throws a plain Error for ValueError
  return `${e?.name ?? typeof e} (UNEXPECTED: ${e?.stack ?? e})`;
}
const failed = (e) => ({ error: { type: typeName(e), message: e?.message } });
function capture(fn) { try { return { ok: norm(fn()) }; } catch (e) { return failed(e); } }
async function captureAsync(fn) { try { return { ok: norm(await fn()) }; } catch (e) { return failed(e); } }

// ---- generated.js is current ---------------------------------------------------------------
{
  const root = join(here, "..");
  const run = spawnSync("python", [join(root, "scripts", "make_generated_js.py"), "--check"], { cwd: root, encoding: "utf-8" });
  record("generated.js is what scripts/make_generated_js.py writes", run.status === 0, "generated.js",
    `${run.stdout}${run.stderr}${run.error ? run.error.message : ""}`.trim());
}

// ---- oracle 1: views -----------------------------------------------------------------------
golden.views.strategies.forEach((entry, idx) => {
  const label = `strategy #${idx} (${entry.kind}) ${short(entry.lines, 120)}`;
  check("views: translation_view", label, entry.translation_view, capture(() => views.translationView(entry.lines)));
  check("views: lint", label, entry.lint, capture(() => lint.lint(entry.lines)));
  check("views: lint.unused", label, entry.unused, capture(() => lint.unused(lint.lint(entry.lines))));
  check("views: left_out_card", label, entry.left_out_card, capture(() => views.leftOutCard(views.translation(entry.lines))));
});
golden.views.texts.forEach((entry, idx) => {
  const label = `text #${idx} ${short(entry.text, 120)}`;
  check("views: counts_note (typed texts)", label, entry.counts_note,
    views.countsNote(inputs.countsRemoved(entry.text), inputs.notesRemoved(entry.text), inputs.headersRemoved(entry.text)));
  check("views: translate flow (typed texts)", label, entry.translate, app.translateView(entry.text));
});
golden.views.counts_note.forEach((e) => check("views: counts_note (counts)", `count=${e.count} notes=${e.notes}`, e.html, views.countsNote(e.count, e.notes)));
golden.views.download_card.forEach((e) => check("views: download_card", `${short(e.typed, 40)} ${e.records}`, e.html, views.downloadCard(e.typed, e.records)));

// ---- stats ---------------------------------------------------------------------------------
golden.stats.interval.forEach((e) => check("stats: exact_interval", `${e.found}/${e.total} level ${e.level}`, e.result, capture(() => stats.exactInterval(e.found, e.total, e.level))));
golden.stats.needed.forEach((e) => check("stats: needed_without_a_miss", `recall ${e.recall} level ${e.level}`, e.result, capture(() => stats.neededWithoutAMiss(e.recall, e.level))));
golden.stats.digest.forEach((e) => check("stats: digest", short(e.items), e.digest, stats.digest(e.items)));
golden.stats.spread.forEach((e) => check("stats: spread", `${e.items.length} ${e.size}`, e.result, stats.spread(e.items, e.size)));
golden.stats.hold_back.forEach((e) => check("stats: hold_back", `${e.items.length} ${e.fraction}`, e.result, capture(() => stats.holdBack(e.items, e.fraction))));
golden.stats.off_peak.forEach((e) => check("stats: off_peak", e.at, e.off_peak, eutils.offPeak(new Date(e.at))));

// ---- oracle 2: record and replay ----------------------------------------------------------
const canon = (params) => JSON.stringify(Object.keys(params).sort().map((k) => [k, params[k]]));
const typeOfBody = (r) => (r.body_fill ? r.body_fill[0].repeat(r.body_fill[1]) : r.body);

function replayer(log) {
  const state = { i: 0, violations: [] };
  const transport = async (endpoint, params) => {
    const want = log[state.i];
    if (!want) {
      state.violations.push(`request #${state.i} (${endpoint} ${canon(params)}) was not recorded`);
      throw new Error(`unrecorded request #${state.i}: ${endpoint} ${canon(params)}`);
    }
    if (want.endpoint !== endpoint || canon(want.params) !== canon(params)) {
      state.violations.push(`request #${state.i} differs: expected ${want.endpoint} ${canon(want.params).slice(0, 300)} got ${endpoint} ${canon(params).slice(0, 300)}`);
      throw new Error(`request #${state.i} does not match the recorded one`);
    }
    state.i++;
    if (want.error) {
      if (want.error.kind === "http") throw new eutils.HttpError(want.error.status);
      throw new eutils.NetworkError(want.error.name, want.error.message);
    }
    return typeOfBody(want);
  };
  return { transport, state };
}

const METHODS = { search: "search", info: "info", matching: "matching", mesh_heading: "meshHeading",
  narrower_drug_classes: "narrowerDrugClasses", describe: "describe", medline: "medline" };

const CALLS = {
  async xray(client, a) {
    const result = await xray.xray(a.lines, a.seeds, client, { detail: a.detail ?? false, title: a.title ?? "Search strategy",
      heldOut: a.held_out ?? [], reveal: a.reveal ?? false, lineCounts: a.line_counts ?? false });
    return { result, html: report.render(result) };
  },
  async headings_search(client, a) {
    const [compiler, query, count, ids, mesh] = await headings.search(client, ovid.parse(a.lines), a.retmax ?? 0);
    return { query, count, ids, mesh, notes: compiler.noteList().map((n) => ({ line: n.line, effect: n.effect, text: n.text, dropped: n.dropped })),
      variants: [...compiler.variants].sort(cmpCodePoints) };
  },
  async export(client, a) {
    const [text, count] = await exportMod.exportRecords(client, a.lines, a.form ?? "nbib");
    return { text, count };
  },
  run_view: (client, a) => views.runView(a.lines, a.known, client, { typed: a.typed ?? null, lineCounts: a.line_counts ?? false }),
  async client(client, a) {
    const out = [];
    for (const [method, args] of a.calls) out.push(await captureAsync(() => client[METHODS[method]](...args)));
    return out;
  },
  app_run: (client, a) => app.runView(a.text, a.known, client, { counts: a.counts ?? false }),
  app_export: (client, a) => app.exportRecords(a.text, a.format, client),
};

for (const sc of golden.scenarios) {
  const label = `scenario "${sc.name}"`;
  const { transport, state } = replayer(sc.requests);
  const sleeps = [];
  let client = null;
  const opts = { ...sc.client };
  if (opts.clock) {
    const times = opts.clock.map((t) => new Date(t));
    let position = 0;
    opts.clock = () => times[Math.min(position++, times.length - 1)];
  }
  const outcome = await captureAsync(async () => {
    client = new eutils.PubMed({ ...opts, transport, sleep: (s) => { sleeps.push(s); } });
    return CALLS[sc.call.fn](client, sc.call.args);
  });
  const violation = state.violations[0];
  check("replay: outcome (results, HTML, errors)", label, sc.outcome, outcome);
  record("replay: same requests in the same order", !violation && state.i === sc.requests.length, label,
    violation || `made ${state.i} of ${sc.requests.length} recorded requests`);
  check("replay: same waits", label, sc.sleeps, sleeps);
  check("replay: requests counted (client.used)", label, sc.used, client ? client.used : null);
  check("replay: PubMed warnings collected", label, sc.warnings, client ? client.warningList() : null);
}

// ---- report --------------------------------------------------------------------------------
let bad = 0;
for (const [stage, s] of Object.entries(stages)) {
  console.log(`${stage}: ${s.ok}/${s.total} matched`);
  for (const b of s.bad.slice(0, 10)) console.log(`  MISMATCH ${b}`);
  bad += s.total - s.ok;
}
console.log(`(floats compared with relative tolerance ${TOLERANCE}: ${tolerated} comparisons needed it)`);
console.log(bad ? `FAILED: ${bad} mismatches` : "ALL MATCH");
process.exit(bad ? 1 : 0);
