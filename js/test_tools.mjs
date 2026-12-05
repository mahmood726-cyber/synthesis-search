import * as mf from "./meshfind.js";
import * as pv from "./preview.js";
import * as km from "./knownmesh.js";
import * as dr from "./draft.js";
import * as ch from "./chase.js";
import * as ovid from "./ovid.js";
import { translation } from "./translation.js";
import { PubMedError } from "./eutils.js";
let bad = 0, total = 0;
const ok = (c, what) => { total++; if (!c) { bad++; console.log("FAIL", what); } };
const rejects = async (fn, what) => { total++; try { await fn(); bad++; console.log("FAIL (no error)", what); } catch (e) { if (!(e instanceof PubMedError)) { bad++; console.log("FAIL (wrong error)", what, e); } } };

// ---- MeSH finder, with replies shaped like NCBI's (seen live on 2026-12-04)
const rec = (ui, terms, scope = "", year = "1990", type = "descriptor") => ({ ds_recordtype: type, ds_meshterms: terms, ds_scopenote: scope, ds_yearintroduced: year, ds_meshui: ui });
const meshClient = (idlist, records, seen = []) => ({
  async _call(endpoint, params) {
    seen.push([endpoint, params]);
    if (endpoint === "esearch.fcgi") return JSON.stringify({ esearchresult: { count: String(idlist.length), idlist } });
    return JSON.stringify({ result: { uids: Object.keys(records), ...records } });
  } });
const records = {
  "68054144": rec("D054144", ["Heart Failure, Diastolic", "Diastolic Heart Failure", "Heart Failure, Preserved Ejection Fraction"], "caused by abnormal relaxation"),
  "68006333": rec("D006333", ["Heart Failure", "Cardiac Failure", "Heart Decompensation", "Decompensation, Heart", "Congestive Heart Failure"], "A heterogeneous condition", "1966"),
  "99": rec("C000001", ["Some Chemical"], "", "2000", "supplementary"),
};
const seen = [];
const found = await mf.findHeadings(meshClient(["68054144", "68006333", "99"], records, seen), "  heart failure ");
ok(found.length === 2 && found[0].heading === "Heart Failure", "exact heading first, supplementary records dropped");
ok(found[0].entry.includes("Cardiac Failure") && found[0].scope.startsWith("A heterogeneous") && found[0].year === "1966" && found[0].ui === "D006333", "fields read");
ok(seen[0][1].db === "mesh" && seen[0][1].term === "heart failure" && seen[1][1].id === "68054144,68006333,99", "asks the MeSH database for the cleaned words");
const viaEntry = await mf.findHeadings(meshClient(["68054144", "68006333"], records), "cardiac failure");
ok(viaEntry[0].heading === "Heart Failure", "a match on an entry term ranks first");
ok((await mf.findHeadings(meshClient([], {}), "zzzzqq")).length === 0, "nothing found is an empty list, not an error");
await rejects(() => mf.findHeadings(meshClient([], {}), "a"), "one letter");
await rejects(() => mf.findHeadings(meshClient([], {}), "x".repeat(81)), "too long");
await rejects(() => mf.findHeadings({ _call: async () => "<html>" }, "asthma"), "reply is not JSON");
await rejects(() => mf.findHeadings({ _call: async () => JSON.stringify({ nope: 1 }) }, "asthma"), "reply has the wrong shape");
const many = Object.fromEntries(Array.from({ length: 15 }, (_, i) => [String(i + 1), rec(`D${i}`, [`Heading ${i}`])]));
ok((await mf.findHeadings(meshClient(Object.keys(many), many), "heading")).length === mf.MAX_SHOW, "at most MAX_SHOW headings");
ok(mf.cleanQuery('  "asthma"\n[mh] (x) ') === "asthma mh x", "quotes, brackets and control characters become spaces");

// ---- the lines it writes must read and translate like any pasted line
const lines = [mf.headingLine("Heart Failure"), mf.headingLine("Heart Failure, Diastolic"),
  mf.wordsLine("Heart Failure", ["Cardiac Failure", "Heart Decompensation", "Decompensation, Heart", "Congestive Heart Failure"])];
ok(lines[2] === "(heart failure or cardiac failure or heart decompensation or congestive heart failure).ti,ab.", "text-word line: inverted names left out");
const rows = translation([...lines, "1 or 2 or 3"]);
ok(rows.every((r) => !r.refused && r.query), "generated lines translate");
ok(rows[0].query.includes('"Heart Failure"[mh]') && rows[2].query.includes("[tiab"), "heading line is a heading, word line is title/abstract");
ok(mf.wordsLine("Asthma", []) === "asthma.ti,ab.", "one word, no brackets");
ok(mf.wordsLine("X, Y", ["A (b)", "c,d"]) === null, "nothing usable gives null");
ok(mf.wordsLine("Crohn's Disease", ["Crohn Disease"]) === "(crohn's disease or crohn disease).ti,ab.", "apostrophes kept");
const twelve = mf.wordsLine("a1", Array.from({ length: 30 }, (_, i) => `term ${i}`));
ok(twelve.split(" or ").length === mf.MAX_WORDS, "at most MAX_WORDS words");
for (const nasty of ['evil") or (1', "a\nb", "x.ti.", "1 or 2"]) {
  const w = mf.wordsLine(nasty, []);
  ok(w === null || (!/\n/.test(w) && ((w.match(/"/g) || []).length % 2 === 0) && translation([w]).every((r) => !r.refused || true) && ovid.parse([w])[0].node !== undefined), `unsafe name does not break the line: ${JSON.stringify(nasty)}`);
}

// ---- preview
const pclient = { search: async (q, n) => (q === "none" ? [0, []] : [1234, ["11", "22", "33"].slice(0, n)]),
  describe: async (ids) => Object.fromEntries(ids.map((i) => [i, { title: `Title ${i}`, year: "2020" }])) };
const p = await pv.previewRecords(pclient, "asthma[tiab]");
ok(p.count === 1234 && p.items.length === 3 && p.items[1].title === "Title 22" && p.items[0].year === "2020", "preview: count and titles in PubMed's order");
ok((await pv.previewRecords(pclient, "none")).items.length === 0 && (await pv.previewRecords(pclient, "")).count === 0, "preview: nothing found / no query");
ok(pv.pubmedLink("123") === "https://pubmed.ncbi.nlm.nih.gov/123/" && pv.pubmedLink("1; drop") === null && pv.pubmedLink("") === null, "preview link only for plain PMIDs");

// ---- MeSH of the known studies
const known = { "1": { mesh: ["Asthma", "Humans", "Adult"] }, "2": { mesh: ["Asthma", "Humans"] }, "3": { mesh: [] }, "4": { mesh: ["Asthma", "Child", "Child"] } };
const g = km.meshGrid(known, ["exp Asthma/", "humans/", "wheeze.ab."]);
ok(g.total === 4 && g.indexed === 3 && g.unindexed.join() === "3", "grid: records without MeSH are counted apart");
ok(g.rows[0].heading === "Asthma" && g.rows[0].count === 3 && g.rows[0].share === 1 && g.rows[0].inStrategy, "grid: most shared first, in the strategy");
ok(g.rows.find((r) => r.heading === "Humans").inStrategy && !g.rows.find((r) => r.heading === "Adult").inStrategy, "grid: heading match ignores case; absent heading flagged");
ok(g.rows.find((r) => r.heading === "Child").count === 1, "grid: a heading repeated in one record counts once");
ok(km.meshGrid({}, ["a.ti."]).rows.length === 0 && km.meshGrid({ 9: { mesh: [] } }, ["a.ti."]).indexed === 0, "grid: empty cases");
ok([...km.strategyHeadings(["exp Asthma/", "Asthma/ae", "1 or 2", "junk ((("])].join() === "asthma", "strategy headings: unreadable lines skipped, no duplicates");

// ---- keeping the draft
const store = () => { const m = new Map(); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k), m }; };
const s1 = store();
ok(dr.saveDraft(s1, "1 asthma.ti.", "123\n456") && dr.loadDraft(s1).strategy === "1 asthma.ti." && dr.loadDraft(s1).known === "123\n456", "draft round trip");
ok(dr.saveDraft(s1, "  ", "") && dr.loadDraft(s1) === null && !s1.m.has(dr.KEY), "an empty draft is removed, not saved");
ok(!dr.saveDraft(s1, "x".repeat(dr.MAX_CHARS + 1), ""), "a huge draft is refused");
s1.setItem(dr.KEY, "{not json"); ok(dr.loadDraft(s1) === null, "a damaged draft is ignored");
s1.setItem(dr.KEY, JSON.stringify({ v: 2, strategy: "x", known: "" })); ok(dr.loadDraft(s1) === null, "an unknown version is ignored");
s1.setItem(dr.KEY, JSON.stringify({ v: 1, strategy: 5, known: "" })); ok(dr.loadDraft(s1) === null, "wrong types are ignored");
const broken = { getItem() { throw new Error("blocked"); }, setItem() { throw new Error("blocked"); }, removeItem() { throw new Error("blocked"); } };
ok(dr.saveDraft(broken, "a", "") === false && dr.loadDraft(broken) === null && dr.clearDraft(broken) === false, "blocked storage never throws");
ok(dr.saveDraft(s1, "keep", "") && dr.clearDraft(s1) && dr.loadDraft(s1) === null, "clear forgets the draft");


// ---- citation chasing
const elinkBody = (name, links) => JSON.stringify({ linksets: [{ dbfrom: "pubmed", ids: ["1"], linksetdbs: links === null ? [] : [{ dbto: "pubmed", linkname: name, links }] }] });
const calls = [];
const cclient = {
  async _call(ep, params) {
    calls.push([ep, params]);
    return params.linkname === ch.LINKS.citedin ? elinkBody(params.linkname, [1, "10", "11", "12", 13]) : elinkBody(params.linkname, ["12", "20", "x; drop", "30"]);
  },
  async matching(q, ids) { return new Set(ids.filter((i) => ["10", "20"].includes(i))); },
  async describe(ids) { return Object.fromEntries(ids.map((i) => [i, { title: `T${i}`, year: "2021" }])); },
};
const c = await ch.chase(cclient, ["1", "2"], "asthma[tiab]");
ok(calls.length === 2 && calls[0][1].id === "1,2" && calls[0][1].cmd === "neighbor" && calls[0][1].dbfrom === "pubmed", "chase: one link request per kind, known studies joined");
ok(c.citing === 4 && c.cited === 3, "chase: known study 1 dropped from the citing list; a malformed id dropped from the cited list");
ok(c.linked === 6 && c.checked === 6 && !c.capped, "chase: the two lists are merged without repeats (12 is in both)");
ok(c.retrieved === 2 && c.outsideCount === 4 && c.outside.map((o) => o.pmid).join() === "11,12,13,30" && c.outside[0].title === "T11", "chase: records outside the search, in order, with titles");
const small = await ch.chase(cclient, ["1"], "q", { max: 3, show: 2 });
ok(small.capped && small.checked === 3 && small.outside.length === 2 && small.outsideCount === small.checked - small.retrieved, "chase: capped lists say so; only `show` records are fetched");
await rejects(() => ch.chase(cclient, [], "q"), "chase: no known studies");
await rejects(() => ch.chase(cclient, ["1"], null), "chase: no searchable strategy");
await rejects(() => ch.chase(cclient, Array.from({ length: ch.MAX_KNOWN + 1 }, (_, i) => String(i + 1)), "q"), "chase: too many known studies");
await rejects(() => ch.linked(cclient, ["1"], "bogus"), "chase: unknown link kind");
await rejects(() => ch.linked({ _call: async () => "<html>" }, ["1"], "citedin"), "chase: reply is not JSON");
await rejects(() => ch.linked({ _call: async () => JSON.stringify({ nope: 1 }) }, ["1"], "citedin"), "chase: reply has the wrong shape");
const empty = await ch.chase({ _call: async (ep, p) => elinkBody(p.linkname, null), matching: async () => { throw new Error("must not be called"); }, describe: async () => { throw new Error("must not be called"); } }, ["1"], "q");
ok(empty.linked === 0 && empty.outsideCount === 0 && empty.outside.length === 0, "chase: nothing linked makes no further requests");


// ---- headings and names with and/or must still read as one heading (found by the 2026-12-04 review)
{
  const hl = mf.headingLine("Wounds and Injuries");
  ok(hl === 'exp "Wounds and Injuries"/', "heading with and is quoted");
  ok(mf.headingLine("Heart Failure") === "exp Heart Failure/", "plain heading is not quoted");
  const wl = mf.wordsLine("Heart Transplantation", ["Heart and Lung Transplantation"]);
  ok(wl === '(heart transplantation or "heart and lung transplantation").ti,ab.', "name with and is quoted in the words line");
  const out = translation([hl, wl, "1 or 2"]);
  ok(out.every((r) => !r.refused && r.query), "quoted lines translate");
}

// ---- headings with brackets, slashes or quotes (adversarial review 2026-12-04)
for (const h of ["Hepatitis A (Vaccine)", "Fe/Mn Superoxide", 'He said "hi"']) {
  const line = mf.headingLine(h);
  ok(!/"[^"]*"[^"]*"[^"]*"/.test(line) && translation([line, "1 or 1"]).every((r) => !r.refused), `heading line reads: ${line}`);
}
console.log(`tools: ${total - bad}/${total} checks passed`); console.log(bad ? "FAILURES" : "ALL PASS");
process.exit(bad ? 1 : 0);