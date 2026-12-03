// Python's int() for the values json.loads gives, and for strings. No Node-only APIs.
import { ValueError } from "./errors.js";
import { pyInt, pyRepr, pyStrip } from "./pystr.js";

/** int(s) for a str, as a BigInt: surrounding space, a sign, digits of any script, single underscores. */
export function intFromString(s) {
  const m = /^([+-]?)(\p{Nd}+(?:_\p{Nd}+)*)$/u.exec(pyStrip(s));
  if (!m) throw new ValueError(`invalid literal for int() with base 10: ${pyRepr(s)}`);
  const v = pyInt(m[2].replace(/_/g, ""));
  return m[1] === "-" ? -v : v;
}

/** int(x) for a JSON value, as a Number (bool is 0 or 1, a float is truncated). */
export function intOf(x) {
  if (typeof x === "boolean") return x ? 1 : 0;
  if (typeof x === "number") {
    if (Number.isNaN(x)) throw new ValueError("cannot convert float NaN to integer");
    if (!Number.isFinite(x)) {
      const error = new Error("cannot convert float infinity to integer");
      error.name = "OverflowError";
      throw error;
    }
    return Math.trunc(x);
  }
  if (typeof x === "string") return Number(intFromString(x));
  throw new TypeError(`int() argument must be a string or a number, not '${x === null ? "NoneType" : Array.isArray(x) ? "list" : "dict"}'`);
}
