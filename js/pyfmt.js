// Python formatting helpers: html.escape, "{n:,}", "{x:.0%}", quote_plus, json.dumps, str() of JSON values.
import { cmpCodePoints, cpLen, cpSlice, pyRepr } from "./pystr.js";
import { utf8 } from "./bytes.js";

/** html.escape(s, quote=True) */
export function escape(s) {
  return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#x27;");
}

/** str.replace(a, b, 1) with literal strings (no $ patterns). */
export function replace1(s, a, b) {
  const i = s.indexOf(a);
  return i < 0 ? s : s.slice(0, i) + b + s.slice(i + a.length);
}

/** format(n, ",") for an integer. */
export function commas(n) {
  const s = String(n), neg = s.startsWith("-");
  const digits = neg ? s.slice(1) : s;
  return (neg ? "-" : "") + digits.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

// The exact value of a double as [mantissa, exponent]: |x| = m * 2^e.
function decompose(x) {
  const view = new DataView(new ArrayBuffer(8));
  view.setFloat64(0, x);
  const bits = view.getBigUint64(0);
  const exp = Number((bits >> 52n) & 0x7ffn), frac = bits & ((1n << 52n) - 1n);
  return exp === 0 ? [frac, -1074] : [frac | (1n << 52n), exp - 1075];
}

/** format(x, ".{digits}f"): exact decimal expansion, ties to even, as Python does. */
export function fixed(x, digits = 0) {
  if (!Number.isFinite(x)) throw new RangeError("fixed: not finite");
  const negative = x < 0 || Object.is(x, -0);
  const [m, e] = decompose(Math.abs(x));
  const scale = 10n ** BigInt(digits);
  let q;
  if (e >= 0) q = (m << BigInt(e)) * scale;
  else {
    const num = m * scale, den = 1n << BigInt(-e);
    q = num / den;
    const r2 = (num % den) * 2n;
    if (r2 > den || (r2 === den && q % 2n === 1n)) q += 1n;
  }
  let s = q.toString().padStart(digits + 1, "0");
  if (digits) s = s.slice(0, -digits) + "." + s.slice(-digits);
  return (negative ? "-" : "") + s;
}

/** format(x, ".0%") */
export const percent0 = (x) => fixed(x * 100, 0) + "%";

/** urllib.parse.quote_plus(s) */
export function quotePlus(s) {
  let out = "";
  for (const b of utf8(s)) {
    const ch = String.fromCharCode(b);
    if (/[A-Za-z0-9_.\-~]/.test(ch)) out += ch;
    else if (b === 0x20) out += "+";
    else out += "%" + b.toString(16).toUpperCase().padStart(2, "0");
  }
  return out;
}

/** str(value) / repr(value) for what json.loads gives. */
export function pyRepr2(v) {
  if (v === null || v === undefined) return "None";
  if (v === true) return "True";
  if (v === false) return "False";
  if (typeof v === "number") return Number.isInteger(v) ? String(v) : String(v);
  if (typeof v === "string") return pyRepr(v);
  if (Array.isArray(v)) return "[" + v.map(pyRepr2).join(", ") + "]";
  return "{" + Object.keys(v).map((k) => `${pyRepr(k)}: ${pyRepr2(v[k])}`).join(", ") + "}";
}
export const pyStr = (v) => (typeof v === "string" ? v : pyRepr2(v));

/**
 * json.dumps(v, indent=1, ensure_ascii=False, sort_keys=True). Numbers must be integers (the
 * receipt holds no floats; a float would print differently from Python, so it is refused).
 */
export function jsonDumps(v, level = 0) {
  const pad = (n) => "\n" + " ".repeat(n);
  if (v === null || v === undefined) return "null";
  if (v === true) return "true";
  if (v === false) return "false";
  if (typeof v === "number") {
    if (!Number.isInteger(v)) throw new RangeError("jsonDumps: only integers are supported");
    return String(v);
  }
  if (typeof v === "string") return JSON.stringify(v);
  if (Array.isArray(v)) {
    if (!v.length) return "[]";
    return "[" + v.map((x) => pad(level + 1) + jsonDumps(x, level + 1)).join(",") + pad(level) + "]";
  }
  const keys = Object.keys(v).sort(cmpCodePoints);
  if (!keys.length) return "{}";
  return "{" + keys.map((k) => pad(level + 1) + JSON.stringify(k) + ": " + jsonDumps(v[k], level + 1))
    .join(",") + pad(level) + "}";
}

/** s[:limit] counted in code points. */
export { cpLen, cpSlice };
