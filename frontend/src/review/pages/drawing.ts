// Drawing a box on a page and picking what lies there. A mouse draws whenever it is dragged. Fingers and pens scroll,
// until the author asks to draw: then a drag draws, and so do two taps on opposite corners.

import { clamp } from "../../shared/clamp";
import type { Rect } from "../../shared/types";
import type { ViewerProps } from "../viewer";
import styles from "./drawing.module.css";
import { area, spot } from "./marks";

interface DrawingHandlers extends Pick<ViewerProps, "onPick" | "onPickMark" | "onBox"> {
  /** The next drag or tap draws, or no longer does. */
  onArmed: (armed: boolean) => void;
}

/** Pixels the pointer travels before a press becomes a drag, and the smallest box that counts. */
const drag = (type: string) => (type === "mouse" ? 5 : 10);
const SMALLEST = { width: 8, height: 6 };
/** How far beside a mark a finger or pen may land: thin marks can be hit in a height of 24 pixels. */
const REACH = 12;

interface Corner {
  page: HTMLElement;
  x: number;
  y: number;
}

/** Listens on the element that holds the pages until `life` aborts; returns what arms the next drag or tap. The box is
 * styled directly, without a render. */
export function enableDrawing(
  desk: HTMLElement,
  { onPick, onPickMark, onBox, onArmed }: DrawingHandlers,
  life: AbortSignal,
): (on: boolean) => void {
  let armed = false;
  let press: (() => void) | null = null;
  let corner: (Corner & { dot: HTMLElement }) | null = null;

  const forget = () => {
    corner?.dot.remove();
    corner = null;
  };
  const arm = (on: boolean) => {
    if (on === armed) return;
    armed = on;
    desk.toggleAttribute("data-armed", on); // the styles stop the browser from scrolling under the finger that draws
    forget();
    onArmed(on);
  };
  const send = (page: HTMLElement, box: Omit<Rect, "p">, ghost: HTMLElement) => {
    arm(false);
    Object.assign(ghost.style, area(box));
    ghost.classList.add(styles.sent);
    page.append(ghost);
    void onBox({ p: Number(page.dataset.p), ...box }).finally(() => ghost.remove());
  };
  /** The first tap sets a corner, the second the one opposite. */
  const tap = (at: Corner) => {
    const box = corner?.page === at.page && between(corner, at);
    forget();
    if (box && counts(box, at.page)) return send(at.page, box, ghostNode());
    const dot = ghostNode();
    dot.classList.add(styles.corner);
    Object.assign(dot.style, spot(at));
    at.page.append(dot);
    corner = { ...at, dot };
  };

  const begin = (page: HTMLElement, target: HTMLElement, down: PointerEvent) => {
    const over = new AbortController();
    const signal = AbortSignal.any([over.signal, life]);
    const ghost = ghostNode();
    const start = cornerAt(page, down);
    const type = down.pointerType;
    const draws = armed || type === "mouse";
    let box: Omit<Rect, "p"> | null = null;
    let moved = false;
    const stop = () => {
      over.abort();
      ghost.remove();
      press = null;
    };
    press = stop;
    if (draws) leaveField();
    window.addEventListener(
      "pointermove",
      (event) => {
        if (event.pointerId !== down.pointerId) return;
        moved ||= Math.hypot(event.clientX - down.clientX, event.clientY - down.clientY) >= drag(type);
        if (!moved || !draws) return;
        if (!box) page.append(ghost);
        box = between(start, cornerAt(page, event));
        Object.assign(ghost.style, area(box));
      },
      { signal },
    );
    // a second finger is there to change the size of the pages; the hand that rests beside a pen is not
    window.addEventListener(
      "pointerdown",
      (event) => {
        if (event.pointerId !== down.pointerId && event.pointerType === type) stop();
      },
      { signal, capture: true },
    );
    window.addEventListener(
      "pointercancel",
      (event) => {
        if (event.pointerId === down.pointerId) stop();
      },
      { signal },
    );
    window.addEventListener(
      "pointerup",
      (event) => {
        if (event.pointerId !== down.pointerId) return;
        stop();
        if (box) {
          if (counts(box, page)) send(page, box, ghost);
        } else if (armed) {
          tap(start);
        } else if (!moved) {
          leaveField();
          const { n, mark } = (type === "mouse" ? target : nearest(page, down))?.dataset ?? {};
          if (n) onPick(Number(n));
          else if (mark) onPickMark(mark);
        }
      },
      { signal },
    );
  };

  desk.addEventListener(
    "pointerdown",
    (down) => {
      const page = pageUnder(down);
      if (page && !press && !down.button && down.isPrimary) begin(page, down.target as HTMLElement, down);
    },
    { signal: life },
  );
  // the press moves the focus nowhere and selects nothing; a finger's tap is followed by this event too
  desk.addEventListener(
    "mousedown",
    (down) => {
      if (!down.button && pageUnder(down)) down.preventDefault();
    },
    { signal: life },
  );
  window.addEventListener(
    "keydown",
    (event) => {
      if (event.key !== "Escape" || !(press || armed)) return;
      event.stopPropagation();
      press?.();
      arm(false);
    },
    { signal: life, capture: true },
  );
  return arm;
}

function pageUnder({ target }: Event): HTMLElement | null {
  const node = target as HTMLElement;
  return node.closest("button") ? null : node.closest<HTMLElement>("[data-p]");
}

function ghostNode(): HTMLElement {
  const ghost = document.createElement("div");
  ghost.className = styles.draw;
  return ghost;
}

const leaveField = () => (document.activeElement as HTMLElement | null)?.blur();

function cornerAt(page: HTMLElement, { clientX, clientY }: PointerEvent): Corner {
  const now = page.getBoundingClientRect();
  return { page, x: clamp((clientX - now.left) / now.width, 0, 1), y: clamp((clientY - now.top) / now.height, 0, 1) };
}

const between = (a: Corner, b: Corner) => ({
  x: Math.min(a.x, b.x),
  y: Math.min(a.y, b.y),
  w: Math.abs(a.x - b.x),
  h: Math.abs(a.y - b.y),
});

function counts(box: Omit<Rect, "p">, page: HTMLElement): boolean {
  const { width, height } = page.getBoundingClientRect();
  return box.w * width >= SMALLEST.width && box.h * height >= SMALLEST.height;
}

/** The mark or number nearest to where a finger landed, if one is in reach; the one on top where several lie. */
function nearest(page: HTMLElement, { clientX, clientY }: PointerEvent): HTMLElement | null {
  let found: HTMLElement | null = null;
  let least = REACH;
  for (const mark of page.querySelectorAll<HTMLElement>("[data-marks]:not([hidden]) > *")) {
    const { left, right, top, bottom } = mark.getBoundingClientRect();
    const far = Math.hypot(Math.max(left - clientX, 0, clientX - right), Math.max(top - clientY, 0, clientY - bottom));
    if (far <= least) {
      found = mark;
      least = far;
    }
  }
  return found;
}
