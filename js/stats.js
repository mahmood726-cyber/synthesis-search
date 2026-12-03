// Port of allsearch/stats.py: uncertainty for recall measured on a handful of known studies.
// math.lgamma and math.fsum are written out as CPython computes them, so that the same
// arithmetic is done in the same order.
import { sha256Hex, utf8 } from "./bytes.js";
import { cmpCodePoints } from "./pystr.js";
import { ValueError } from "./errors.js";

const LANCZOS_G = 6.024680040776729583740234375;
const NUM = [23531376880.410759688572007674451636754734846804940, 42919803642.649098768957899047001988850926355848959,
  35711959237.355668049440185451547166705960488635843, 17921034426.037209699919755754458931112671403265390,
  6039542586.3520280050642916443072979210699388420708, 1439720407.3117216736632230727949123939715485786772,
  248874557.86205415651146038641322942321632125127801, 31426415.585400194380614231628318205362874684987640,
  2876370.6289353724412254090516208496135991145378768, 186056.26539522349504029498971604569928220784236328,
  8071.6720023658162106380029022722506138218516325024, 210.82427775157934587250973392071336271166969580291,
  2.5066282746310002701649081771338373386264310793408];
const DEN = [0.0, 39916800.0, 120543840.0, 150917976.0, 105258076.0, 45995730.0, 13339535.0, 2637558.0,
  357423.0, 32670.0, 1925.0, 66.0, 1.0];

function lanczosSum(x) {
  let num = 0.0, den = 0.0;
  if (x < 5.0) {
    for (let i = NUM.length; --i >= 0;) { num = num * x + NUM[i]; den = den * x + DEN[i]; }
  } else {
    for (let i = 0; i < NUM.length; i++) { num = num / x + NUM[i]; den = den / x + DEN[i]; }
  }
  return num / den;
}

/** math.lgamma(x) for x > 0 (all this module needs). */
export function lgamma(x) {
  if (x === Math.floor(x) && x <= 2.0) return 0.0;
  if (x < 1e-20) return -Math.log(x);
  let r = Math.log(lanczosSum(x)) - LANCZOS_G;
  r += (x - 0.5) * (Math.log(x + LANCZOS_G - 0.5) - 1);
  return r;
}

/** math.fsum(values): exactly rounded sum. */
export function fsum(values) {
  const partials = [];
  for (let x of values) {
    let i = 0;
    for (let y of partials) {
      if (Math.abs(x) < Math.abs(y)) { const t = x; x = y; y = t; }
      const hi = x + y, lo = y - (hi - x);
      if (lo) partials[i++] = lo;
      x = hi;
    }
    partials.length = i;
    partials.push(x);
  }
  let n = partials.length, hi = 0.0;
  if (n > 0) {
    hi = partials[--n];
    let lo = 0.0;
    while (n > 0) {
      const x = hi, y = partials[--n];
      hi = x + y;
      lo = y - (hi - x);
      if (lo !== 0.0) break;
    }
    if (n > 0 && ((lo < 0.0 && partials[n - 1] < 0.0) || (lo > 0.0 && partials[n - 1] > 0.0))) {
      const y = lo * 2.0, x = hi + y;
      if (y === x - hi) hi = x;
    }
  }
  return hi;
}

/** P(first <= X <= last) for X ~ Binomial(n, p), 0 < p < 1. */
function tail(n, p, first, last) {
  const logP = Math.log(p), logQ = Math.log1p(-p);
  const terms = [];
  for (let k = first; k <= last; k++) {
    terms.push(Math.exp(lgamma(n + 1) - lgamma(k + 1) - lgamma(n - k + 1) + k * logP + (n - k) * logQ));
  }
  return fsum(terms);
}

function solve(fn, target, increasing) {
  let low = 1e-12, high = 1 - 1e-12;
  for (let i = 0; i < 100; i++) {
    const middle = (low + high) / 2;
    if ((fn(middle) < target) === increasing) low = middle; else high = middle;
  }
  return (low + high) / 2;
}

/** Two-sided Clopper-Pearson interval [lower, upper], or null when there is nothing to measure. */
export function exactInterval(found, total, level = 0.95) {
  if (!(found >= 0 && found <= total)) throw new ValueError("found must lie between 0 and total");
  if (total === 0) return null;
  const half = (1 - level) / 2;
  const lower = found === 0 ? 0.0 : solve((p) => tail(total, p, found, total), half, true);
  const upper = found === total ? 1.0 : solve((p) => tail(total, p, 0, found), half, false);
  return [lower, upper];
}

/** Known studies, all found, before the interval's lower limit reaches recall. */
export function neededWithoutAMiss(recall = 0.95, level = 0.95) {
  if (!(recall > 0 && recall < 1)) throw new ValueError("recall must lie strictly between 0 and 1");
  return Math.ceil(Math.log((1 - level) / 2) / Math.log(recall));
}

/** Order-independent fingerprint of a list of identifiers. */
export function digest(items) {
  return sha256Hex(utf8(Array.from(items, String).sort(cmpCodePoints).join("\n")));
}

/** Up to size identifiers in a fixed pseudo-random order, the same every time. */
export function spread(pmids, size) {
  const ranked = [...new Set(Array.from(pmids, String))]
    .map((p) => [sha256Hex(utf8(p)), p]).sort((a, b) => cmpCodePoints(a[0], b[0]));
  return ranked.map((r) => r[1]).slice(0, size);
}

/** Split known studies into [tuning, heldOut], the same way every time. */
export function holdBack(pmids, fraction) {
  if (!(fraction > 0 && fraction < 1)) throw new ValueError("the held-back fraction must lie strictly between 0 and 1");
  const unique = [...new Set(Array.from(pmids, String))];
  const count = pyRound(unique.length * fraction);
  if (!(count > 0 && count < unique.length)) {
    throw new ValueError(`${unique.length} known studies are too few to hold back ${fraction}`);
  }
  const held = new Set(spread(unique, count));
  return [unique.filter((p) => !held.has(p)), unique.filter((p) => held.has(p))];
}

/** round(x) with ties to even. */
function pyRound(x) {
  const f = Math.floor(x), d = x - f;
  if (d < 0.5) return f;
  if (d > 0.5) return f + 1;
  return f % 2 === 0 ? f : f + 1;
}
