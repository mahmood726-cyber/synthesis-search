// Port of allsearch/terms.py: the "What to look for" words, written the way people write them
// in PubMed. Brackets and NOT are refused with a message rather than turned into something else.
import { ValueError } from "./errors.js";
import { NSP, cmpCodePoints, cpLen, splitWS, stripChars } from "./pystr.js";

export const MAX_ALTERNATIVES = 5;
export const MAX_TOKENS = 12;
export const MAX_CHARS = 300;
// \S is Python's (Unicode white space); no u flag, so a surrogate pair is two non-space units.
const TOKEN = () => new RegExp(`"([^"]*)"|(${NSP}+)`, "g");
const OR_ALONE = new RegExp(`(?<!${NSP})OR(?!${NSP})`);

/**
 * [[[text, isPhrase], ...], ...]: alternatives, each a list of terms that must all appear.
 * phrase = true keeps a box without quotes or OR together as one phrase.
 */
export function parse(text, phrase = false) {
  text = splitWS((text || "").replace(/“/g, '"').replace(/”/g, '"')).join(" ");
  if (!text) return [];
  if (cpLen(text) > MAX_CHARS) throw new ValueError(`a box can hold at most ${MAX_CHARS} characters for the registers`);
  if (text.includes("(") || text.includes(")")) {
    throw new ValueError("brackets are not read by the registers here: write alternatives as A OR B");
  }
  if (text.split('"').length - 1 & 1) throw new ValueError('a quotation mark is not closed: write "like this"');
  if (!text.includes('"') && !OR_ALONE.test(text) && phrase) {
    const words = splitWS(text.replace(/[,;]/g, " "));
    return words.length ? [[[words.join(" "), true]]] : [];
  }
  const alternatives = [];
  let current = [];
  for (const match of text.matchAll(TOKEN())) {
    const quoted = match[1], bare0 = match[2];
    if (quoted !== undefined) {
      const words = splitWS(quoted).join(" ");
      if (words) current.push([words, true]);
      continue;
    }
    const bare = stripChars(bare0, ",;");
    if (bare === "OR") {
      if (!current.length) throw new ValueError("OR needs words on both sides");
      alternatives.push(current);
      current = [];
    } else if (bare === "AND" || bare === "") {
      continue;
    } else if (bare === "NOT") {
      throw new ValueError("NOT is not read by the registers here: remove it and look through the results");
    } else {
      current.push([bare, false]);
    }
  }
  if (!current.length) throw new ValueError("OR needs words on both sides");
  alternatives.push(current);
  if (alternatives.some((a) => a.length > MAX_TOKENS)) {
    throw new ValueError(`use at most ${MAX_TOKENS} words or phrases between ORs`);
  }
  return alternatives;
}

/**
 * The searches to run: [{condition: [terms], rest: [terms]}]. The condition and intervention
 * boxes keep plain words together as a phrase; the other box takes them as separate words.
 */
export function expand(condition = "", intervention = "", other = "") {
  const boxes = [parse(condition, true), parse(intervention, true), parse(other)].map((b) => (b.length ? b : [[]]));
  const out = [];
  for (const c of boxes[0]) for (const i of boxes[1]) for (const o of boxes[2]) {
    if (c.length || i.length || o.length) out.push({ condition: c, rest: [...i, ...o] });
  }
  if (out.length > MAX_ALTERNATIVES) {
    throw new ValueError(`these words make ${out.length} searches; at most ${MAX_ALTERNATIVES} are run: use fewer ORs`);
  }
  return out;
}

/** Terms as a registry reads them: a phrase of several words in quotes. */
export function quoted(terms) {
  return terms.map(([t, isPhrase]) => (isPhrase && t.includes(" ") ? `"${t}"` : t));
}

/** All terms of one search joined by AND. */
export function anded(alternative) {
  return quoted([...alternative.condition, ...alternative.rest]).join(" AND ");
}

/** One reply from the replies of several searches: trials joined (the first copy of a number kept). */
export function combine(replies) {
  if (replies.length === 1) return replies[0];
  const seen = new Map();
  for (const reply of replies) for (const trial of reply.trials) if (!seen.has(trial.id)) seen.set(trial.id, trial);
  const left = replies.reduce((n, r) => n + Math.max(0, r.total - r.trials.length), 0);
  const stamps = replies.map((r) => r.data_timestamp);
  if (!stamps.length) throw new ValueError("max() iterable argument is empty");
  return { trials: [...seen.values()], total: seen.size + left, sent: { searches: replies.map((r) => r.sent) },
           data_timestamp: stamps.reduce((a, b) => (cmpCodePoints(b, a) > 0 ? b : a)) };
}
