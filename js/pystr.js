// Small helpers that reproduce Python string behaviour (str.strip, str.split, len, repr,
// splitlines, int) so the ports of ovid.py / pubmed.py / inputs.py behave identically.
// Pure ES, no Node-only APIs.

// Python's str.isspace() / str.split() whitespace, spelled for use inside a regex class.
export const WS = "\\t-\\r\\x1c-\\x1f \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000";
export const SP = `[${WS}]`;       // Python \s
export const NSP = `[^${WS}]`;     // Python \S
export const DIG = "\\p{Nd}";      // Python \d (use with the u flag)
export const WORD = "[\\p{L}\\p{N}_]"; // Python \w (use with the u flag)

function isWsCode(c) {
  return (c >= 9 && c <= 13) || (c >= 0x1c && c <= 0x20) || c === 0x85 || c === 0xa0 ||
    c === 0x1680 || (c >= 0x2000 && c <= 0x200a) || c === 0x2028 || c === 0x2029 ||
    c === 0x202f || c === 0x205f || c === 0x3000;
}

/** str.strip() / lstrip() / rstrip() with no argument. */
export function pyStrip(s) { return pyRstrip(pyLstrip(s)); }
export function pyLstrip(s) {
  let i = 0;
  while (i < s.length && isWsCode(s.charCodeAt(i))) i++;
  return s.slice(i);
}
export function pyRstrip(s) {
  let j = s.length;
  while (j > 0 && isWsCode(s.charCodeAt(j - 1))) j--;
  return s.slice(0, j);
}

/** str.strip(chars) / lstrip(chars) / rstrip(chars): chars is a string of characters. */
export function stripChars(s, chars, left = true, right = true) {
  const set = new Set(Array.from(chars));
  const a = Array.from(s);
  let i = 0, j = a.length;
  if (left) while (i < j && set.has(a[i])) i++;
  if (right) while (j > i && set.has(a[j - 1])) j--;
  return a.slice(i, j).join("");
}

/** str.split() with no argument. */
export function splitWS(s) {
  const out = [];
  let cur = "";
  for (let i = 0; i < s.length; i++) {
    if (isWsCode(s.charCodeAt(i))) { if (cur) { out.push(cur); cur = ""; } }
    else cur += s[i];
  }
  if (cur) out.push(cur);
  return out;
}

/** str.isspace() */
export function isSpace(s) {
  if (!s) return false;
  for (let i = 0; i < s.length; i++) if (!isWsCode(s.charCodeAt(i))) return false;
  return true;
}

/** str.splitlines() */
export function splitlines(s) {
  if (!s) return [];
  const parts = s.split(/\r\n|[\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029]/);
  if (parts[parts.length - 1] === "") parts.pop();
  return parts;
}

/** len(s) in code points. */
export function cpLen(s) {
  let n = s.length;
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    if (c >= 0xd800 && c <= 0xdbff && i + 1 < s.length) {
      const d = s.charCodeAt(i + 1);
      if (d >= 0xdc00 && d <= 0xdfff) { n--; i++; }
    }
  }
  return n;
}

/** s[start:end] counted in code points (start/end >= 0, end optional). */
export function cpSlice(s, start, end) { return Array.from(s).slice(start, end).join(""); }

const NONPRINT = /[\p{Cc}\p{Cf}\p{Cs}\p{Co}\p{Cn}\p{Zl}\p{Zp}\p{Zs}]/u;
const hex = (n, w) => n.toString(16).padStart(w, "0");

/** repr(str) */
export function pyRepr(s) {
  const quote = s.includes("'") && !s.includes('"') ? '"' : "'";
  let out = quote;
  for (const ch of s) {
    const cp = ch.codePointAt(0);
    if (ch === quote || ch === "\\") out += "\\" + ch;
    else if (ch === "\t") out += "\\t";
    else if (ch === "\n") out += "\\n";
    else if (ch === "\r") out += "\\r";
    else if (ch === " ") out += " ";
    else if (NONPRINT.test(ch)) {
      out += cp < 0x100 ? "\\x" + hex(cp, 2) : cp < 0x10000 ? "\\u" + hex(cp, 4) : "\\U" + hex(cp, 8);
    } else out += ch;
  }
  return out + quote;
}

/** repr(list_of_str) */
export function pyReprList(items) { return "[" + items.map(pyRepr).join(", ") + "]"; }

const ND = /^\p{Nd}$/u;
function isNdCode(cp) { return cp >= 0 && cp <= 0x10ffff && ND.test(String.fromCodePoint(cp)); }
function digitValue(cp) {
  let n = 0;
  while (isNdCode(cp - 1 - n)) n++;  // decimal digits come in aligned runs of ten
  return n % 10;
}

/** int(s) for a string of decimal digits (any script); returns a BigInt. */
export function pyInt(s) {
  let out = "";
  for (const ch of s) out += String(digitValue(ch.codePointAt(0)));
  return BigInt(out);
}

/** str.isdecimal() */
export function isDecimal(s) { return /^\p{Nd}+$/u.test(s); }
/** str.isalpha() */
export function isAlpha(s) { return /^\p{L}+$/u.test(s); }
/** str.isalnum() */
export function isAlnum(s) { return /^[\p{L}\p{N}]+$/u.test(s); }

/** Compare strings by code point, as Python sorts. */
export function cmpCodePoints(a, b) {
  const x = Array.from(a), y = Array.from(b);
  const n = Math.min(x.length, y.length);
  for (let i = 0; i < n; i++) {
    const d = x[i].codePointAt(0) - y[i].codePointAt(0);
    if (d) return d;
  }
  return x.length - y.length;
}
