// Structural identity of parse-tree nodes (Python's frozen dataclasses compare and hash by value).
export function nodeKey(node) {
  if (node === null || node === undefined) return "null";
  if (Array.isArray(node)) return "[" + node.map(nodeKey).join(",") + "]";
  if (typeof node === "object") {
    return node.constructor.name + "{" + Object.keys(node).map((k) => `${JSON.stringify(k)}:${nodeKey(node[k])}`).join(",") + "}";
  }
  return JSON.stringify(node);
}
export const sameNode = (a, b) => nodeKey(a) === nodeKey(b);
