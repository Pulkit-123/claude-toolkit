// Data extremes: reshape the app's own JSON so lists are empty, huge, or full of odd text. Pure.
export const SHAPES = ["empty", "one", "many", "long", "naughty"];
export const MANY = 10000;
const LONG = "Unbroken".repeat(60);

// spec: { lists: ["rows", ...], textFields: ["title", ...], id: "id" }. The first list is the main one.
export function reshape(payload, shape, spec, naughty) {
  const out = structuredClone(payload);
  const id = spec.id || "id";
  const rowsOf = (name) => (Array.isArray(out[name]) ? out[name] : []);
  const [main, ...others] = spec.lists;
  if (shape === "empty" || shape === "one") {
    out[main] = shape === "one" ? rowsOf(main).slice(0, 1) : [];
    for (const name of others) out[name] = [];
    return out;
  }
  if (shape === "many") {
    const seed = rowsOf(main);
    out[main] = seed.length ? Array.from({ length: MANY }, (_, i) => ({ ...seed[i % seed.length], [id]: `stress-${i}` })) : [];
    return out;
  }
  if (shape !== "long" && shape !== "naughty") throw new Error(`unknown data shape: ${shape}`);
  let next = 0;
  for (const name of spec.lists) {
    for (const row of rowsOf(name)) {
      for (const field of spec.textFields) row[field] = shape === "long" ? LONG : naughty[next++ % naughty.length];
    }
  }
  return out;
}
