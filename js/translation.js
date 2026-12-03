// Port of allsearch/web.py translation(raw): per-line PubMed translation rows.
import * as ovid from "./ovid.js";
import { Compiler, Untranslatable } from "./pubmed.js";

/** Does this line only join earlier lines (and dates)? Mirrors web._combines. */
function combines(node) {
  return ovid.walk(node).every((n) => n instanceof ovid.Ref || n instanceof ovid.Bool ||
    n instanceof ovid.Not || n instanceof ovid.Dates || n instanceof ovid.UnsupportedLimit);
}

/**
 * Line by line: translated, translated with a difference, or refused.
 * `raw` is the list of strategy line strings. Each row: {number, text, query, refused,
 * notes: [Note], combines, heading}.
 */
export function translation(raw) {
  const lines = ovid.parse(raw);
  const rows = [];
  for (const line of lines) {
    const compiler = new Compiler(lines);
    let query, why;
    try {
      query = compiler.query(null, line.number); why = "";
    } catch (error) {
      if (!(error instanceof Untranslatable)) throw error;
      query = ""; why = error.message;
    }
    const notes = compiler.noteList().filter((n) => n.line === line.number);
    rows.push({
      number: line.number, text: raw[line.number - 1], query, refused: why, notes,
      combines: !line.error && combines(line.node),
      heading: !line.error && ovid.walk(line.node).some((n) => n instanceof ovid.Heading),
    });
  }
  // Some things are only left out once lines are joined, above all inside NOT.
  const joined = new Compiler(lines);
  try {
    joined.query(null, lines.length);
  } catch (error) {
    if (!(error instanceof Untranslatable)) throw error;
    return rows;
  }
  for (const note of joined.noteList()) {
    if (note.line >= 1 && note.line <= rows.length) {
      const notes = rows[note.line - 1].notes;
      if (!notes.some((n) => n.key() === note.key())) notes.push(note);
    }
  }
  return rows;
}
