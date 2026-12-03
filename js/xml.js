// A small, strict XML reader with the parts of Python's ElementTree that eutils.describe needs.
// It is used in the browser and in Node alike, so both read PubMed's XML the same way.
// Not supported (as for PubMed's efetch): namespaces (prefixes stay part of the tag name),
// internal DTD subsets that define entities.

export class XmlParseError extends Error {
  constructor(message) { super(message); this.name = "ParseError"; }
}

export class Element {
  constructor(tag, attrs) { this.tag = tag; this.attrs = attrs; this.text = null; this.tail = null; this.children = []; }
}

const ENTITIES = { lt: "<", gt: ">", amp: "&", quot: '"', apos: "'" };
const NAME = /^[^\s/>=<&'"!?]+$/u;

function decode(s) {
  return s.replace(/&(#x[0-9A-Fa-f]+|#[0-9]+|[A-Za-z_][\w.\-]*);/g, (m, body) => {
    if (body[0] === "#") {
      const cp = body[1] === "x" ? parseInt(body.slice(2), 16) : parseInt(body.slice(1), 10);
      if (!(cp === 9 || cp === 10 || cp === 13 || (cp >= 0x20 && cp <= 0xd7ff) ||
            (cp >= 0xe000 && cp <= 0xfffd) || (cp >= 0x10000 && cp <= 0x10ffff))) {
        throw new XmlParseError("reference to invalid character number");
      }
      return String.fromCodePoint(cp);
    }
    if (!(body in ENTITIES)) throw new XmlParseError(`undefined entity &${body};`);
    return ENTITIES[body];
  });
}

function checkText(s) {
  if (s.includes("&") && /&(?!(#x[0-9A-Fa-f]+|#[0-9]+|[A-Za-z_][\w.\-]*);)/.test(s)) {
    throw new XmlParseError("not well-formed (invalid token)");
  }
  // eslint-disable-next-line no-control-regex
  if (/[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]/.test(s)) throw new XmlParseError("not well-formed (invalid character)");
  if (s.includes("]]>")) throw new XmlParseError("not well-formed (invalid token)");
}

/** ET.fromstring(text): the root Element, or XmlParseError. */
export function fromString(input) {
  let s = input.replace(/\r\n?/g, "\n");
  if (s.charCodeAt(0) === 0xfeff) s = s.slice(1);
  let i = 0;
  const fail = (msg) => { throw new XmlParseError(msg + ` (offset ${i})`); };
  const stack = [];
  let root = null;

  const addText = (t) => {
    if (!t) return;
    const top = stack[stack.length - 1];
    if (!top) { if (/\S/.test(t)) fail("junk outside the root element"); return; }
    const last = top.children[top.children.length - 1];
    if (last) last.tail = (last.tail ?? "") + t; else top.text = (top.text ?? "") + t;
  };

  while (i < s.length) {
    if (s[i] !== "<") {
      let j = s.indexOf("<", i);
      if (j < 0) j = s.length;
      const raw = s.slice(i, j);
      checkText(raw);
      addText(stack.length ? decode(raw) : raw);
      i = j;
      continue;
    }
    if (s.startsWith("<!--", i)) {
      const j = s.indexOf("-->", i + 4);
      if (j < 0) fail("unclosed comment");
      if (s.slice(i + 4, j).includes("--")) fail("'--' inside a comment");
      i = j + 3;
    } else if (s.startsWith("<![CDATA[", i)) {
      const j = s.indexOf("]]>", i + 9);
      if (j < 0 || !stack.length) fail("bad CDATA section");
      addText(s.slice(i + 9, j));
      i = j + 3;
    } else if (s.startsWith("<?", i)) {
      const j = s.indexOf("?>", i + 2);
      if (j < 0) fail("unclosed processing instruction");
      i = j + 2;
    } else if (s.startsWith("<!DOCTYPE", i)) {
      if (root || stack.length) fail("DOCTYPE in the wrong place");
      let depth = 0, quote = "";
      let j = i + 9;
      for (; j < s.length; j++) {
        const c = s[j];
        if (quote) { if (c === quote) quote = ""; continue; }
        if (c === '"' || c === "'") quote = c;
        else if (c === "[") depth++;
        else if (c === "]") depth--;
        else if (c === ">" && depth <= 0) break;
      }
      if (j >= s.length) fail("unclosed DOCTYPE");
      if (s.slice(i, j).includes("<!ENTITY")) fail("entity declarations are not supported");
      i = j + 1;
    } else if (s.startsWith("</", i)) {
      const j = s.indexOf(">", i);
      if (j < 0) fail("unclosed end tag");
      const name = s.slice(i + 2, j).replace(/[ \t\n]+$/, "");
      const top = stack.pop();
      if (!top || top.tag !== name) fail("mismatched tag");
      i = j + 1;
    } else {
      // A start tag: name, attributes, then > or />.
      let j = i + 1;
      while (j < s.length && !/[\s/>]/.test(s[j])) j++;
      const tag = s.slice(i + 1, j);
      if (!NAME.test(tag)) fail("bad tag name");
      const attrs = new Map();
      for (;;) {
        while (j < s.length && /\s/.test(s[j])) j++;
        if (j >= s.length) fail("unclosed tag");
        if (s[j] === ">" || s[j] === "/") break;
        let k = j;
        while (k < s.length && !/[\s=>/]/.test(s[k])) k++;
        const name = s.slice(j, k);
        if (!NAME.test(name)) fail("bad attribute name");
        j = k;
        while (j < s.length && /\s/.test(s[j])) j++;
        if (s[j] !== "=") fail("attribute without a value");
        j++;
        while (j < s.length && /\s/.test(s[j])) j++;
        const q = s[j];
        if (q !== '"' && q !== "'") fail("attribute value not quoted");
        const end = s.indexOf(q, j + 1);
        if (end < 0) fail("unclosed attribute value");
        const raw = s.slice(j + 1, end);
        if (raw.includes("<")) fail("'<' in an attribute value");
        checkText(raw);
        if (attrs.has(name)) fail("duplicate attribute");
        attrs.set(name, decode(raw.replace(/[\t\n]/g, " ")));
        j = end + 1;
        if (j < s.length && !/[\s/>]/.test(s[j])) fail("no space between attributes");
      }
      const el = new Element(tag, attrs);
      const parent = stack[stack.length - 1];
      if (parent) parent.children.push(el);
      else if (root) fail("more than one root element");
      else root = el;
      if (s[j] === "/") {
        if (s[j + 1] !== ">") fail("bad empty-element tag");
        i = j + 2;
      } else {
        stack.push(el);
        i = j + 1;
      }
    }
  }
  if (stack.length) fail("unclosed element");
  if (!root) fail("no element found");
  return root;
}

/** Every element below `el`, parent first (el itself not included). */
export function* descendants(el) {
  for (const c of el.children) { yield c; yield* descendants(c); }
}
/** el.iter(tag): el itself, then every element below it, filtered by tag. */
export function* iter(el, tag) {
  if (el.tag === tag) yield el;
  for (const d of descendants(el)) if (d.tag === tag) yield d;
}
/** el.find(tag) for a direct child. */
export const child = (el, tag) => el.children.find((c) => c.tag === tag) ?? null;
/** el.findtext(path) for a list of direct-child steps: null if absent, "" if empty. */
export function findtext(el, path) {
  let cur = el;
  for (const step of path) { cur = cur && child(cur, step); }
  return cur ? (cur.text ?? "") : null;
}
/** "".join(el.itertext()) */
export function textOf(el) {
  let out = el.text ?? "";
  for (const c of el.children) out += textOf(c) + (c.tail ?? "");
  return out;
}
