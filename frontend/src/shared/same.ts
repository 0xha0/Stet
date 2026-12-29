// Keeping what did not change between two answers of the service, so that only the rest is drawn again.

export const same = (a: unknown, b: unknown) => a === b || JSON.stringify(a) === JSON.stringify(b);

/** `next`, or `old` if they say the same. */
export const kept = <T>(old: T, next: T): T => (same(old, next) ? old : next);

/** `next`, with every item that did not change taken from `old`; `old` itself if nothing changed. */
function keptItems<T>(old: T[], next: T[], id: (item: T) => unknown): T[] {
  const known = new Map(old.map((item) => [id(item), item]));
  const items = next.map((item) => {
    const was = known.get(id(item));
    return was === undefined ? item : kept(was, item);
  });
  return items.length === old.length && items.every((item, i) => item === old[i]) ? old : items;
}

/** `next`, with every part that did not change taken from `old`; `old` itself if nothing changed. `items` names the
 * lists in which one item can stay when another changes, and what tells their items apart. */
export function merged<T extends object>(
  old: T,
  next: T,
  items: { [K in keyof T]?: T[K] extends (infer I)[] ? (item: I) => unknown : never },
): T {
  const parts = (Object.keys(next) as (keyof T)[]).map((key) => {
    const id = items[key] as ((item: unknown) => unknown) | undefined;
    return [
      key,
      id ? keptItems(old[key] as unknown[], next[key] as unknown[], id) : kept(old[key], next[key]),
    ] as const;
  });
  const stays = parts.length === Object.keys(old).length && parts.every(([key, part]) => part === old[key]);
  return stays ? old : (Object.fromEntries(parts) as T);
}
