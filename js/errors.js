// Python's ValueError, so callers can tell "bad input" (shown to the person) from a fault of ours.
export class ValueError extends Error {
  constructor(message) { super(message); this.name = "ValueError"; }
}
