import { calm, OUT, TIME } from "../../shared/motion";
import type { CardHandle } from "./IssueCard";

const GLIDE = "glide";
const glide = (node: Element, frames: Keyframe[], options: KeyframeAnimationOptions) =>
  node.animate(frames, { id: GLIDE, easing: OUT, ...options });

interface Was {
  rect: DOMRect;
  open: boolean;
}

/** Let a card slide from where it was to where it is, and unroll if it opened: downwards, at the pace of the cards that
 * make room for it. */
function move({ element, open }: CardHandle, was: Was, is: DOMRect, inSight: boolean): void {
  const by = was.rect.top - is.top;
  if (Math.abs(by) > 1 && inSight)
    glide(element, [{ transform: `translateY(${by}px)` }, { transform: "none" }], { duration: TIME.long });
  if (was.open || !open) return;
  const cut = `inset(-2px -2px ${is.height - was.rect.height}px -2px round var(--radius-card))`;
  const whole = "inset(-2px -2px -2px -2px round var(--radius-card))";
  glide(element, [{ clipPath: cut }, { clipPath: whole }], { duration: TIME.long });
  fadeIn(open.element);
}

const fadeIn = (node: Element) =>
  glide(node, [{ opacity: 0 }, { opacity: 1 }], { duration: TIME.short, easing: "ease-out" });

/** Let a card that is gone fade out in `ghosts`, `top` pixels down the list. */
function fadeOut(element: HTMLElement, top: number, ghosts: HTMLElement): void {
  element.inert = true;
  Object.assign(element.style, {
    position: "absolute",
    margin: "0",
    left: "var(--space-12)",
    right: "var(--space-12)",
    top: `${top}px`,
    zIndex: "1",
  });
  ghosts.append(element);
  const frames = [
    { opacity: 1, transform: "none" },
    { opacity: 0, transform: "scale(.97)" },
  ];
  element
    .animate(frames, { duration: TIME.short, easing: OUT, fill: "forwards" })
    .finished.finally(() => element.remove());
}

/** Read where the cards of the list are on the screen; the function returned lets them slide from there to where
 * they are by then. A card that is new fades in, one that opened unrolls, one that is gone fades out where it stood,
 * in `ghosts`. A slide that is under way goes on from where it is. */
export function slide(list: HTMLElement, cards: () => CardHandle[], ghosts: HTMLElement): () => void {
  if (calm()) return () => {};
  const before = new Map<HTMLElement, Was>(
    cards().map(({ element, open }) => [element, { rect: element.getBoundingClientRect(), open: Boolean(open) }]),
  );
  return () => {
    const view = list.getBoundingClientRect();
    const near = ({ top, bottom }: DOMRect) => bottom > view.top - 200 && top < view.bottom + 200;
    const now = cards();
    for (const { element } of now)
      for (const running of element.getAnimations({ subtree: true })) if (running.id === GLIDE) running.cancel();
    for (const card of now) {
      const was = before.get(card.element);
      const is = card.element.getBoundingClientRect();
      before.delete(card.element);
      if (was) move(card, was, is, near(was.rect) || near(is));
      else if (near(is)) fadeIn(card.element);
    }
    for (const [element, { rect }] of before)
      if (near(rect)) fadeOut(element, rect.top - view.top + list.scrollTop, ghosts);
  };
}
