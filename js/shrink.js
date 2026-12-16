// Mirror of allsearch/shrink.py: write a PubMed query with fewer truncated words, without changing
// what it means. A tree is a string (one term) or {op, parts}.

const TOKEN = /\(|\)|\s+(?:AND|OR|NOT)\s+|(?:"[^"]*"|\[[^\]]*\]|[^()"\[])+?(?=\s+(?:AND|OR|NOT)\s+|[()]|$)/g;
// Only in these fields is "stem*" known to include every longer word with the same start.
const TRUNCATED = /^([A-Za-z0-9]+)\*\[(ti|tiab|ot)\]$/;
const TERM = /^([A-Za-z0-9]+)\*?\[(ti|tiab|ot)\]$/;

export function parse(text) {
  const tokens = (text.match(TOKEN) || []).map((t) => t.trim());
  if (tokens.join("").replace(/ /g, "") !== text.replace(/ /g, "")) throw new Error("query not read in full");
  let position = 0;
  const node = () => {
    const token = tokens[position++];
    if (token === undefined) throw new Error("query ends early");
    if (token !== "(") return token;
    const parts = [node()], ops = [];
    while (tokens[position] !== ")") {
      if (position >= tokens.length) throw new Error("query ends early");
      ops.push(tokens[position++]);
      parts.push(node());
    }
    position++;
    if (new Set(ops).size > 1) throw new Error("mixed operators in one bracket");
    if (ops.length) return { op: ops[0], parts };
    if (typeof parts[0] !== "string") throw new Error("doubled brackets");
    return `(${parts[0]})`; // a bracketed range of dates: one term
  };
  const tree = node();
  if (position !== tokens.length) throw new Error("text after the query");
  return tree;
}

export function render(tree) {
  if (typeof tree === "string") return tree;
  return "(" + tree.parts.map(render).join(` ${tree.op} `) + ")";
}

function stars(tree) {
  if (typeof tree === "string") return tree.split("*").length - 1;
  return tree.parts.reduce((n, p) => n + stars(p), 0);
}

function withoutCovered(parts) {
  const stems = parts.map((p) => (typeof p === "string" ? TRUNCATED.exec(p) : null)).filter(Boolean);
  return parts.filter((part) => {
    const term = typeof part === "string" ? TERM.exec(part) : null;
    if (!term) return true;
    const word = term[1].toLowerCase();
    return !stems.some((s) => {
      if (s[2] !== term[2] || !word.startsWith(s[1].toLowerCase())) return false;
      // a shorter stem, or "stem*" beside the plain word "stem"
      return s[1].length < term[1].length || (!part.includes("*") && s[1].toLowerCase() === word);
    });
  });
}

const isAnd = (p) => typeof p !== "string" && p.op === "AND";

function factor(parts) {
  for (;;) {
    const seen = new Map(); // text of a child -> [child, how many ANDs hold it]
    for (const part of parts) {
      if (!isAnd(part)) continue;
      for (const child of part.parts) {
        const key = render(child);
        const entry = seen.get(key) || [child, 0];
        entry[1]++;
        seen.set(key, entry);
      }
    }
    let best = null, saving = 0;
    for (const [key, [child, count]] of seen) {
      if ((count - 1) * stars(child) > saving) { best = [key, child]; saving = (count - 1) * stars(child); }
    }
    if (best === null) return parts;
    const rest = [], kept = [];
    let at = null;
    for (const part of parts) {
      if (isAnd(part) && part.parts.some((c) => render(c) === best[0])) {
        if (at === null) at = kept.length;
        const others = part.parts.filter((c) => render(c) !== best[0]);
        rest.push(others.length === 1 ? others[0] : { op: "AND", parts: others });
      } else kept.push(part);
    }
    kept.splice(at, 0, { op: "AND", parts: [simplify({ op: "OR", parts: rest }), best[1]] });
    parts = kept;
  }
}

export function simplify(tree) {
  if (typeof tree === "string") return tree;
  const op = tree.op;
  let parts = tree.parts.map(simplify);
  if (op === "NOT") return { op, parts }; // order matters: nothing is moved
  const unique = new Map();
  for (const part of parts) {
    for (const p of typeof part !== "string" && part.op === op ? part.parts : [part]) {
      const key = render(p);
      if (!unique.has(key)) unique.set(key, p);
    }
  }
  parts = [...unique.values()];
  if (op === "OR") parts = factor(withoutCovered(parts));
  return parts.length === 1 ? parts[0] : { op, parts };
}

/** The same query with fewer wildcards, or the query itself if it cannot be read. */
export function shorter(query) {
  let result;
  try { result = render(simplify(parse(query))); } catch (e) { return query; }
  return result.split("*").length < query.split("*").length ? result : query;
}
