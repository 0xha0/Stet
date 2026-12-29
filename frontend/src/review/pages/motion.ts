// What moves on the pages. The animations run beside the styles, so a render does not disturb them.
import { calm, OUT, TIME } from "../../shared/motion";

/** Marks appear line after line like strokes of a highlighter, or fade in under reduced motion. After a scroll of `far`
 * pixels they wait for the page to come to rest. */
export function stroke(marks: Iterable<Element>, far: number): void {
  const still = calm();
  const wait = far > 40 && !still ? TIME.long : 0;
  const frames: Keyframe[] = still
    ? [{ opacity: 0, offset: 0 }]
    : [{ backgroundSize: "0% 100%" }, { backgroundSize: "100% 100%" }];
  [...marks].forEach((mark, i) => {
    mark.animate(frames, { duration: TIME.long, easing: OUT, delay: wait + Math.min(i, 6) * 45, fill: "backwards" });
  });
}

export function stamp(badges: Iterable<Element>): void {
  if (calm()) return;
  for (const badge of badges)
    badge.animate([{ scale: 1 }, { scale: 1.5, offset: 0.35 }, { scale: 1 }], { duration: TIME.show, easing: OUT });
}
