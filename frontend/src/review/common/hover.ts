import type { PointerEvent } from "react";

/** The handlers of a side of the page that tell which issue the pointer is over. `find`: the issue an element belongs
 * to. */
export const hovering = (find: (target: Element) => number | null, onHover: (n: number | null) => void) => ({
  onPointerOver: ({ target }: PointerEvent) => onHover(find(target as Element)),
  // a pointer that is gone altogether, like a finger that was lifted, leaves things as they are
  onPointerLeave: ({ relatedTarget }: PointerEvent) => {
    if (relatedTarget) onHover(null);
  },
});
