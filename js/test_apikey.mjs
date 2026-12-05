import * as A from "./app_api.js";
import * as eutils from "./eutils.js";
let bad = 0, total = 0;
const ok = (c, what) => { total++; if (!c) { bad++; console.log("FAIL", what); } };

const seen = [];
const fake = async (url, init) => { seen.push({ url, body: String(init.body), init }); return { ok: true, text: async () => "{}" }; };
const KEY = "abcDEF0123456789abcDEF0123456789";

// no key: nothing extra is sent
await A.fetchTransport(fake)("esearch.fcgi", { term: "asthma" });
ok(!seen[0].body.includes("api_key"), "no key, no api_key field");

// with a key: in the POST body, not the address, and only to NCBI
await A.fetchTransport(fake, () => KEY)("esearch.fcgi", { term: "asthma" });
ok(new URLSearchParams(seen[1].body).get("api_key") === KEY, "key sent in the body");
ok(!seen[1].url.includes(KEY) && seen[1].url.startsWith("https://eutils.ncbi.nlm.nih.gov/"), "key not in the address; host is NCBI");
ok(seen[1].init.method === "POST", "still a POST");
ok(!JSON.stringify(seen[1].init.headers).includes(KEY), "key not in a header");

// the key can change between requests (set, then removed)
let k = KEY; const t = A.fetchTransport(fake, () => k);
await t("esummary.fcgi", {}); k = ""; await t("esummary.fcgi", {});
ok(seen[2].body.includes("api_key") && !seen[3].body.includes("api_key"), "key follows the current setting");

// the registry transport never carries it
ok(A.fetchGet.length <= 1, "registry transport takes no key");

// what counts as a key; pacing
for (const good of [KEY, "a".repeat(20), "0".repeat(64)]) ok(A.validKey(good), `valid ${good.length}`);
for (const badKey of ["", "short", " " + KEY, KEY + "&x=1", "a".repeat(65), "key with spaces 1234567890", null, undefined, "abc%20def1234567890abcdef"]) ok(!A.validKey(badKey), `invalid ${String(badKey)}`);
ok(A.DELAY_WITH_KEY < A.DELAY_NO_KEY && 1 / A.DELAY_NO_KEY <= 3 && 1 / A.DELAY_WITH_KEY <= 10, "pacing stays within 3/s without a key and 10/s with one");

// a key error is a plain HTTP error, not a leak of the key
const failing = async () => ({ ok: false, status: 400, statusText: "Bad Request" });
try { await A.fetchTransport(failing, () => KEY)("esearch.fcgi", {}); ok(false, "should throw"); }
catch (e) { ok(!String(e.message).includes(KEY), "error text does not hold the key"); }

// ---- a request that never answers stops at the timeout, and Cancel stops it at once
const hangs = (url, init) => new Promise((_, reject) => {
  const stopNow = () => reject(Object.assign(new Error("aborted"), { name: "AbortError" }));
  if (init.signal.aborted) stopNow(); else init.signal.addEventListener("abort", stopNow);
});
try { await A.fetchTransport(hangs, () => "", { timeoutMs: 40 })("esearch.fcgi", {}); ok(false, "should time out"); }
catch (e) { ok(e.name === "NetworkError" && /no reply within/.test(e.message), "timeout is a plain network error naming the wait"); }
const stop = new AbortController();
const pending = A.fetchTransport(hangs, () => "", { timeoutMs: 5000, getSignal: () => stop.signal })("esearch.fcgi", {});
setTimeout(() => stop.abort(), 20);
try { await pending; ok(false, "should be cancelled"); } catch (e) { ok(/cancelled/.test(e.message), "Cancel aborts the request at once"); }
const done = stop.signal; // already aborted: a later request from the same cancelled client stops immediately
try { await A.fetchTransport(hangs, () => "", { getSignal: () => done })("esearch.fcgi", {}); ok(false, "x"); } catch (e) { ok(/cancelled/.test(e.message), "an aborted signal stops later requests too"); }

// ---- Retry-After is read, bounded and waited out; no header behaves as before
const limited = async () => ({ ok: false, status: 429, statusText: "Too Many Requests", headers: { get: (n) => (n === "Retry-After" ? "7" : null) } });
try { await A.fetchTransport(limited)("esearch.fcgi", {}); } catch (e) { ok(e.status === 429 && e.retryAfter === 7, "Retry-After seconds are kept on the error"); }
const dated = async () => ({ ok: false, status: 503, statusText: "x", headers: { get: () => "Wed, 21 Oct 2026 07:28:00 GMT" } });
try { await A.fetchTransport(dated)("esearch.fcgi", {}); } catch (e) { ok(e.retryAfter === undefined, "a Retry-After date is ignored"); }
for (const [header, want] of [[7, 7], [500, 30], [undefined, 1]]) {
  const waits = [];
  const client = A.makeClient(async () => { const e = new eutils.HttpError(429, "x"); if (header !== undefined) e.retryAfter = header; throw e; },
    { retries: 2, delay: 0, sleep: async (n) => { waits.push(n); } });
  try { await client.search("asthma"); } catch { /* expected */ }
  ok(waits.includes(want), `429 with Retry-After ${header} waits ${want} s (waited ${JSON.stringify(waits)})`);
}

// ---- Cancel is flagged and never retried; no Retry-After header is no Retry-After; listeners are released
{
  const ctl = new AbortController();
  const stuck = (url, init) => new Promise((_, reject) => init.signal.addEventListener("abort", () => reject(Object.assign(new Error("a"), { name: "AbortError" }))));
  let tries = 0;
  const client = A.makeClient(async (e, p) => { tries++; return A.fetchTransport(stuck, () => "", { getSignal: () => ctl.signal })(e, p); }, { retries: 3, delay: 0, sleep: async () => {} });
  setTimeout(() => ctl.abort(), 20);
  try { await client.search("asthma"); ok(false, "should stop"); } catch (e) { ok(tries === 1 && /cancelled/.test(e.message), `a cancelled request is tried once, not retried (tries ${tries})`); }
  const noHeader = async () => ({ ok: false, status: 429, statusText: "x", headers: { get: () => null } });
  try { await A.fetchTransport(noHeader)("e", {}); } catch (e) { ok(e.retryAfter === undefined, "a missing Retry-After header is not read as 0"); }
  let added = 0, removed = 0;
  const sig = { aborted: false, addEventListener() { added++; }, removeEventListener() { removed++; } };
  const fine = async () => ({ ok: true, text: async () => "ok" });
  await A.fetchTransport(fine, () => "", { getSignal: () => sig })("e", {});
  ok(added === 1 && removed === 1, "the abort listener is removed after a request");
  const getHangs = A.fetchGet(stuck, { timeoutMs: 30 });
  try { await getHangs("https://example.test/x"); ok(false, "x"); } catch (e) { ok(/no reply within/.test(e.message), "registry requests time out too"); }
}

console.log(`apikey: ${total - bad}/${total} checks passed`); console.log(bad ? "FAILURES" : "ALL PASS");
process.exit(bad ? 1 : 0);
