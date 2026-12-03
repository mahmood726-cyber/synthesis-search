// Stage 3 oracles (js/golden/golden3.json, from scripts/make_golden3.py): the ClinicalTrials.gov part.
//   1. pure cases: terms.js, the registry preview, the edit form, the translate page with the three
//      registry boxes, the trial page from hand-made inputs, the receipt;
//   2. record and replay: every scenario is run against the replies the Python clients were given
//      (one recorded log for PubMed, one for the registry); the JavaScript must make the same
//      requests in the same order on each, wait the same times, count the same, and produce equal
//      results and string-identical HTML.
// Exit code 1 on any mismatch.
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { setClock } from "./clock.js";
import * as eutils from "./eutils.js";
import * as registry from "./registry.js";
import * as studies from "./studies.js";
import * as studiesView from "./studies_view.js";
import * as terms from "./terms.js";
import * as views from "./views.js";
import * as receipt from "./receipt.js";
import * as app from "./app_api.js";
import { ValueError } from "./errors.js";
import { cmpCodePoints } from "./pystr.js";
import { StrategyError } from "./ovid.js";
import { Untranslatable } from "./pubmed.js";

const here = dirname(fileURLToPath(import.meta.url));
const golden = JSON.parse(readFileSync(process.argv[2] || join(here, "golden", "golden3.json"), "utf-8"));
const clockNow = new Date(golden.clock.now);
setClock({ now: () => clockNow, today: () => golden.clock.today });

// ---- comparison (as in test_golden2.mjs) ----------------------------------------------------------
const TOLERANCE = 1e-12;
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
    return Math.abs(a - b) <= TOLERANCE * Math.max(Math.abs(a), Math.abs(b));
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
  if (e?.name === "RuntimeError" || e?.name === "OverflowError") return e.name;
  if (e instanceof registry.RegistryError) return "RegistryError";
  if (e instanceof ValueError) return "ValueError";
  if (e instanceof StrategyError) return "StrategyError";
  if (e instanceof Untranslatable) return "Untranslatable";
  if (e instanceof eutils.BudgetExhausted) return "BudgetExhausted";
  if (e instanceof eutils.PubMedError) return "PubMedError";
  if (e instanceof TypeError) return "TypeError";
  if (e?.constructor === Error) return "ValueError"; // inputs.js throws a plain Error for ValueError
  return `${e?.name ?? typeof e} (UNEXPECTED: ${e?.stack ?? e})`;
}
const failed = (e) => ({ error: { type: typeName(e), message: e?.message } });
function capture(fn) { try { return { ok: norm(fn()) }; } catch (e) { return failed(e); } }
async function captureAsync(fn) { try { return { ok: norm(await fn()) }; } catch (e) { return failed(e); } }

// ---- oracle 1: pure cases -------------------------------------------------------------------------
for (const [i, c] of golden.pure.terms.entries()) {
  const label = `terms #${i} ${c.fn} ${short(c.args, 100)}`;
  const got = capture(() => terms[c.fn](...c.args));
  check("terms: parse, expand, combine", label, c.result, got);
  if (c.anded) {
    const expanded = terms.expand(...c.args);
    check("terms: anded", label, c.anded, expanded.map((a) => terms.anded(a)));
    check("terms: quoted", label, c.quoted, expanded.map((a) => terms.quoted([...a.condition, ...a.rest])));
  }
}
golden.pure.register_preview.forEach((c, i) => check("views: register_preview", `#${i} ${short(c.terms, 100)}`, c.html, views.registerPreview(c.terms)));
golden.pure.edit_form.forEach((c, i) => check("views: edit_form with the registry boxes", `#${i} ${short(c.args, 100)}`, c.html, views.editForm(...c.args)));
golden.pure.translate.forEach((c, i) => check("app: translate flow with the registry boxes", `#${i} ${short(c.text, 40)} ${short(c.terms, 80)}`,
  c.result, app.translateView(c.text, { terms: c.terms })));
golden.pure.render.forEach((c) => {
  const linked = { ...c.linked, papers: new Map(Object.entries(c.linked.papers)), other_trials: new Map(Object.entries(c.linked.other_trials)) };
  check("studies_view: render from hand-made inputs", c.label, c.html, studiesView.render(c.found, linked));
});
golden.pure.receipt.forEach((c) => {
  const a = c.args;
  const built = receipt.build({ search: a.search, ctgov: a.ctgov ?? null, words: a.words ?? "", ctgovError: a.ctgov_error ?? "", asked: a.asked ?? false });
  check("receipt: build with ClinicalTrials.gov", c.label, c.built, built);
  check("receipt: card with ClinicalTrials.gov", c.label, c.html, receipt.card(built));
});

// ---- oracle 2: record and replay ------------------------------------------------------------------
const canon = (params) => JSON.stringify(Object.keys(params).sort().map((k) => [k, params[k]]));
const bodyOf = (r) => (r.body_fill ? r.body_fill[0].repeat(r.body_fill[1]) : r.body);

function raised(error) {
  if (error.kind === "http") return new eutils.HttpError(error.status);
  if (error.kind === "network") return new eutils.NetworkError(error.name, error.message);
  if (error.name === "ValueError") return new ValueError(error.message);
  const e = new Error(error.message);
  e.name = error.name;
  return e;
}

function pubReplayer(log) {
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
    if (want.error) throw raised(want.error);
    return bodyOf(want);
  };
  return { transport, state };
}

function regReplayer(log) {
  const state = { i: 0, violations: [] };
  const transport = async (url) => {
    const want = log[state.i];
    if (!want) {
      state.violations.push(`request #${state.i} (${url}) was not recorded`);
      throw new Error(`unrecorded registry request #${state.i}: ${url}`);
    }
    if (want.url !== url) {
      state.violations.push(`request #${state.i} differs: expected ${want.url.slice(0, 400)} got ${url.slice(0, 400)}`);
      throw new Error(`registry request #${state.i} does not match the recorded one`);
    }
    state.i++;
    if (want.error) throw raised(want.error);
    return bodyOf(want);
  };
  return { transport, state };
}

const CALLS = {
  registry_search: (c, r, a) => r.search(a),
  link: (c, r, a) => studies.link(c, a.query, a.trials, a.named_limit),
  async link_render(c, r, a) {
    const linked = await studies.link(c, a.query, a.found.trials);
    return { linked, html: studiesView.render(a.found, linked) };
  },
  section: (c, r, a) => studiesView.section(c, a.query, a.terms, r, a.limit ?? null),
  run_view: (c, r, a) => views.runView(a.lines, a.known, c, { terms: a.terms, registry: r, typed: a.typed ?? null, lineCounts: a.line_counts ?? false }),
  app_run: (c, r, a) => app.runView(a.text, a.known, c, { counts: a.counts ?? false, terms: a.terms, registry: r }),
};

const settle = () => new Promise((resolve) => setTimeout(resolve, 0));

for (const sc of golden.scenarios) {
  const label = `scenario "${sc.name}"`;
  const pub = pubReplayer(sc.pubmed.requests), reg = regReplayer(sc.registry.requests);
  const psleeps = [], rsleeps = [];
  let client = null, registryClient = null;
  const outcome = await captureAsync(async () => {
    client = new eutils.PubMed({ ...sc.pubmed.opts, transport: pub.transport, sleep: (s) => { psleeps.push(s); } });
    registryClient = new registry.Registry({ ...sc.registry.opts, transport: reg.transport, sleep: (s) => { rsleeps.push(s); } });
    return CALLS[sc.call.fn](client, registryClient, sc.call.args);
  });
  await settle(); await settle(); // a search started ahead may still be finishing
  check("replay: outcome (results, HTML, errors)", label, sc.outcome, outcome);
  for (const [name, replay, rec] of [["PubMed", pub, sc.pubmed], ["registry", reg, sc.registry]]) {
    const violation = replay.state.violations[0];
    record(`replay: same ${name} requests in the same order`, !violation && replay.state.i === rec.requests.length, label,
      violation || `made ${replay.state.i} of ${rec.requests.length} recorded requests`);
  }
  check("replay: same PubMed waits", label, sc.pubmed.sleeps, psleeps);
  check("replay: same registry waits", label, sc.registry.sleeps, rsleeps);
  check("replay: PubMed requests counted (client.used)", label, sc.pubmed.used, client ? client.used : null);
  check("replay: registry requests counted (registry.used)", label, sc.registry.used, registryClient ? registryClient.used : null);
}

// ---- report ---------------------------------------------------------------------------------------
let bad = 0;
for (const [stage, s] of Object.entries(stages)) {
  console.log(`${stage}: ${s.ok}/${s.total} matched`);
  for (const b of s.bad.slice(0, 10)) console.log(`  MISMATCH ${b}`);
  bad += s.total - s.ok;
}
console.log(bad ? `FAILED: ${bad} mismatches` : "ALL MATCH");
process.exit(bad ? 1 : 0);
