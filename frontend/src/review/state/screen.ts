// What the state asks of the parts on the screen; they implement it.
import type { Badge, Rect } from "../../shared/types";

/** How the list goes from one state to the next: the cards `slide` to their new places; they do, and what the author
 * reads or writes in `keep`s its place on the screen; or they `jump`; or it is another list, which `fade`s in. */
export type Change = "slide" | "keep" | "jump" | "fade";

export interface ListScreen {
  /** Call before a change of the list, and what it returns once the change is drawn. */
  hold(how: Change): () => void;
  /** Bring a card into view: all of it if it fits, else what is new in it with what follows. */
  reveal(n: number | null, instant?: boolean): void;
  /** How far the list is scrolled, and going back there. */
  place(): number;
  restore(top: number): void;
  revealMark(): void;
  /** Give the keyboard to a card. */
  select(n: number): void;
  /** Put the cursor into the reply box of a card. */
  write(n: number): void;
  /** Whether the cursor is in the reply box of a card. */
  writes(n: number): boolean;
}

export interface ViewerScreen {
  /** Scroll to an issue or a mark: its first rectangle, or its page if it has none, a third down the view. Returns how
   * far that is in pixels. `instant`: without a smooth scroll. */
  reveal(target: { page: number; rects: Rect[]; badges?: Badge[] }, instant?: boolean): number;
  /** Show the pages one step larger or smaller, or fit them to the width. */
  zoom(step: 1 | -1 | 0): void;
  /** The scroll position in fractions of all there is, and the way back to it. */
  place(): { x: number; y: number };
  restore(place: { x: number; y: number }): void;
  /** Draw an issue's marks as strokes of a highlighter, once the pages rest after a scroll of `far` pixels. */
  stroke(n: number, far: number): void;
  /** Let the numbers of an issue answer that its status has changed. */
  stamp(n: number): void;
}

/** The search field; it is there while the search is open. */
export interface SearchScreen {
  focus(): void;
  select(): void;
}

/** The parts on the screen that can be moved, while they are there: handed to them as their `ref`. */
export interface Screens {
  list: { current: ListScreen | null };
  viewer: { current: ViewerScreen | null };
  search: { current: SearchScreen | null };
}
