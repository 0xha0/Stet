// The view of the pages: how large they are and what part of them is seen. It writes sizes and scroll positions
// directly, so that they follow the fingers without a render, and tells React once they have settled.

import { clamp } from "../../shared/clamp";
import { smooth } from "../../shared/motion";
import type { Badge, Rect } from "../../shared/types";
import { bounded, stepped, wheelFactor, type Zoom } from "./zoom";

/** The time without a change of size after which sharper images are worth asking for. */
const SETTLED = 400;
/** The time after which a smooth scroll is over in browsers that do not say so. */
const GLIDE = 1000;
/** Pixels two fingers have to part or close before that means a change of size. */
const PINCH = 8;
/** Pixels from the middle of an open issue's number to its rim. */
const NUMBER = 20;

/** A point of a page, in fractions of the page, and where it stands in the view, in fractions of the view. */
interface Place {
  page: HTMLElement;
  x: number;
  y: number;
  atX: number;
  atY: number;
  mark?: boolean;
}
interface Point {
  x: number;
  y: number;
}

export interface Size {
  zoom: Zoom;
  /** the width of a page as it is shown */
  width: number;
}
interface ViewportHandlers {
  /** The size changed; not told while it still follows a gesture. */
  onSize: (size: Size) => void;
  /** The width of a page once it has settled. */
  onSettled: (width: number) => void;
}

export class Viewport {
  private life = new AbortController();
  private observer = new ResizeObserver(() => this.resized());
  private settling?: ReturnType<typeof setTimeout>;
  private frame = 0;
  /** What stays where it is when the size of the view changes. */
  private place: Place | null = null;
  /** Where the last placing left the view: a scroll to there is its echo, not the reader's. */
  private placed: Point | null = null;
  /** Where a smooth scroll is heading. */
  private glide: { page: number; rect?: Rect; badge?: Badge; timer: ReturnType<typeof setTimeout> } | null = null;
  /** The point under a pointer that zooms with the wheel. */
  private wheel: { place: Place; pointer: Point; zoom: number } | null = null;
  private seen = { width: 0, height: 0, page: 0 };
  /** The point between two fingers, how far they are apart and the size they started from. */
  private pinch: { place: Place; apart: number; zoom: number; begun: boolean } | null = null;

  constructor(
    private desk: HTMLElement,
    private real: number,
    private zoom: Zoom,
    private handlers: ViewportHandlers,
  ) {
    const { signal } = this.life;
    this.write();
    this.see();
    this.remember();
    this.observer.observe(desk);
    desk.addEventListener("scroll", () => this.scrolled(), { signal });
    desk.addEventListener("scrollend", () => this.land(), { signal });
    for (const name of ["wheel", "pointerdown", "touchstart"] as const)
      desk.addEventListener(name, () => this.land(), { signal, passive: true });
    this.followWheel(signal);
    this.followFingers(signal);
    this.followSafari(signal);
  }

  destroy(): void {
    this.life.abort();
    this.observer.disconnect();
    clearTimeout(this.settling);
    clearTimeout(this.glide?.timer);
    cancelAnimationFrame(this.frame);
  }

  get size(): Size {
    return { zoom: this.zoom, width: this.seen.page };
  }

  /** The document has pages of another size. */
  resize(real: number): void {
    if (real === this.real) return;
    this.real = real;
    this.zoomTo(this.zoom, this.place);
  }

  /** One step larger or smaller, or 0 to fit the width. The open issue's mark stays where it is, else the middle of the
   * view. */
  step(by: 1 | -1 | 0): void {
    this.zoomTo(by ? stepped(this.factor(), by) : null, this.markInView() ?? this.point({ x: 0.5, y: 0.5 }));
    this.told();
  }

  /** How far to scroll sideways so that a rectangle on a page and the number beside it are in view: not at all if they
   * are. `box` and `view`: where the page and the desk are on the screen. */
  private leftFor(rect: Rect, badge: Badge | undefined, box: DOMRect, view: DOMRect): number {
    const room = this.desk.clientWidth;
    const number = badge ? [badge.x * box.width - NUMBER, badge.x * box.width + NUMBER] : [];
    const start = Math.min(rect.x * box.width, ...number);
    const end = Math.max((rect.x + rect.w) * box.width, ...number);
    const from = box.left - view.left + start;
    const width = end - start;
    if (from >= 0 && from + width <= room) return this.desk.scrollLeft;
    return this.desk.scrollLeft + from - Math.max(12, (room - width) / 2);
  }

  /** Scroll a page, or a rectangle on it, a third down the view, and sideways if the rectangle or its number is out of
   * view; returns how far that is. */
  reveal(p: number, rect?: Rect, badge?: Badge, instant = false): number {
    const page = this.desk.querySelector<HTMLElement>(`[data-p="${p}"]`);
    if (!page) return 0;
    const desk = this.desk;
    const view = desk.getBoundingClientRect();
    const box = page.getBoundingClientRect();
    const top = desk.scrollTop + box.top - view.top + (rect ? rect.y * box.height : 0) - desk.clientHeight / 3;
    const left = rect ? this.leftFor(rect, badge, box, view) : desk.scrollLeft;
    const to = {
      left: clamp(left, 0, desk.scrollWidth - desk.clientWidth),
      top: clamp(top, 0, desk.scrollHeight - desk.clientHeight),
    };
    const far = Math.max(Math.abs(to.top - desk.scrollTop), Math.abs(to.left - desk.scrollLeft));
    const behavior = instant ? "instant" : smooth();
    this.land();
    if (behavior === "smooth" && far > 1)
      this.glide = { page: p, rect, badge, timer: setTimeout(() => this.land(), GLIDE) };
    desk.scrollTo({ ...to, behavior });
    return far;
  }

  /** The scroll position in fractions of all there is. */
  get share(): Point {
    return {
      x: this.desk.scrollLeft / (this.desk.scrollWidth || 1),
      y: this.desk.scrollTop / (this.desk.scrollHeight || 1),
    };
  }

  restore({ x, y }: Point): void {
    this.land();
    this.desk.scrollTo({ left: x * this.desk.scrollWidth, top: y * this.desk.scrollHeight, behavior: "instant" });
    this.remember();
  }

  /** Take note of what is to stay in place: the open issue's mark if it is in view, else the text a third down the
   * view. */
  remember(): void {
    this.place = this.markInView() ?? this.point({ x: 0.5, y: 1 / 3 });
    this.placed = null;
  }

  // ---- size ----

  private factor = () => this.pageWidth() / this.real;
  private pageWidth = () => this.desk.querySelector("[data-p]")?.getBoundingClientRect().width ?? 0;

  private write(): void {
    if (this.zoom === null) this.desk.style.removeProperty("--page");
    else this.desk.style.setProperty("--page", `${this.zoom * this.real}px`);
  }

  private zoomTo(zoom: Zoom, place: Place | null): void {
    this.land();
    this.zoom = zoom;
    this.write();
    this.put(place);
    this.see();
    this.settle();
  }

  /** A change of size is over: tell it, and keep in place from here on what a reader keeps an eye on. */
  private told(): void {
    this.remember();
    this.handlers.onSize(this.size);
  }

  private see(): void {
    this.seen = { width: this.desk.clientWidth, height: this.desk.clientHeight, page: this.pageWidth() };
  }

  private settle(): void {
    clearTimeout(this.settling);
    this.settling = setTimeout(() => {
      if (this.pinch) return; // the pinch says when it is over
      if (this.wheel) this.remember();
      this.wheel = null;
      this.handlers.onSize(this.size);
      this.handlers.onSettled(this.seen.page);
    }, SETTLED);
  }

  private resized(): void {
    const was = this.seen;
    this.see();
    const now = this.seen;
    const wide = now.width !== was.width || now.page !== was.page;
    if (!wide && now.height === was.height) return;
    if (this.glide) this.reveal(this.glide.page, this.glide.rect, this.glide.badge);
    else if (wide || (this.place?.mark && !this.markInView())) this.put(this.place);
    if (wide) this.settle();
  }

  // ---- place ----

  /** The point of a page that lies on a point of the window. */
  private pointOf(page: HTMLElement, x: number, y: number): Place {
    const box = page.getBoundingClientRect();
    const at = this.at({ x, y });
    return { page, x: (x - box.left) / (box.width || 1), y: (y - box.top) / (box.height || 1), atX: at.x, atY: at.y };
  }

  private point(at: Point): Place | null {
    const view = this.desk.getBoundingClientRect();
    const x = view.left + at.x * this.desk.clientWidth;
    const y = view.top + at.y * this.desk.clientHeight;
    const pages = [...this.desk.querySelectorAll<HTMLElement>("[data-p]")];
    const page = pages.find((one) => one.getBoundingClientRect().bottom >= y) ?? pages.at(-1);
    return page ? this.pointOf(page, x, y) : null;
  }

  private at = ({ x, y }: Point): Point => {
    const view = this.desk.getBoundingClientRect();
    return { x: (x - view.left) / (this.desk.clientWidth || 1), y: (y - view.top) / (this.desk.clientHeight || 1) };
  };

  /** The middle of the first of the open issue's marks that is in view. */
  private markInView(): Place | null {
    for (const mark of this.desk.querySelectorAll("[data-marks]:not([hidden]) > [data-rect][data-focus]")) {
      const box = mark.getBoundingClientRect();
      const place = this.pointOf(
        mark.closest<HTMLElement>("[data-p]")!,
        box.left + box.width / 2,
        box.top + box.height / 2,
      );
      if (place.atX >= 0 && place.atX <= 1 && place.atY >= 0 && place.atY <= 1) return { ...place, mark: true };
    }
    return null;
  }

  /** Scroll so that a point of a page stands where it is to be in the view, as far as the pages reach. */
  private put(place: Place | null): void {
    if (!place?.page.isConnected) return;
    const desk = this.desk;
    const view = desk.getBoundingClientRect();
    const box = place.page.getBoundingClientRect();
    const left = desk.scrollLeft + box.left + place.x * box.width - view.left - place.atX * desk.clientWidth;
    const top = desk.scrollTop + box.top + place.y * box.height - view.top - place.atY * desk.clientHeight;
    desk.scrollTo({ left, top, behavior: "instant" });
    this.place = place;
    this.placed = { x: desk.scrollLeft, y: desk.scrollTop };
  }

  private scrolled(): void {
    if (
      this.placed &&
      Math.abs(this.placed.x - this.desk.scrollLeft) < 1 &&
      Math.abs(this.placed.y - this.desk.scrollTop) < 1
    )
      return;
    this.wheel = null;
    this.remember();
  }

  /** A smooth scroll is over, or something else took over from it. */
  private land(): void {
    clearTimeout(this.glide?.timer);
    this.glide = null;
  }

  // ---- gestures ----

  /** Run a change at most once per frame, with the latest values. */
  private next(change: () => void): void {
    cancelAnimationFrame(this.frame);
    this.frame = requestAnimationFrame(change);
  }

  /** Ctrl and the wheel, which is also how a trackpad reports two fingers that part or close. */
  private followWheel(signal: AbortSignal): void {
    this.desk.parentElement!.addEventListener(
      "wheel",
      (event) => {
        if (!event.ctrlKey) return;
        event.preventDefault();
        const pointer = { x: event.clientX, y: event.clientY };
        if (!this.wheel || Math.hypot(pointer.x - this.wheel.pointer.x, pointer.y - this.wheel.pointer.y) > 1) {
          const place = this.point(this.at(pointer));
          if (!place) return;
          this.wheel = { place, pointer, zoom: this.factor() };
        }
        const wheel = this.wheel;
        wheel.zoom = bounded(wheel.zoom * wheelFactor(event));
        this.next(() => this.zoomTo(wheel.zoom, wheel.place));
      },
      { signal, passive: false },
    );
  }

  /** Two fingers on the pages: they hold the point between them. One finger is left to the browser, which scrolls. */
  private followFingers(signal: AbortSignal): void {
    const between = ([a, b]: TouchList) => ({
      apart: Math.max(1, Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY)),
      middle: this.at({ x: (a.clientX + b.clientX) / 2, y: (a.clientY + b.clientY) / 2 }),
    });
    const lift = (event: TouchEvent) => {
      if (!this.pinch || event.targetTouches.length > 1) return;
      this.pinch = null;
      this.told();
      this.settle();
    };
    this.desk.addEventListener(
      "touchstart",
      (event) => {
        if (event.targetTouches.length !== 2) return;
        event.preventDefault();
        const { apart, middle } = between(event.targetTouches);
        const place = this.point(middle);
        this.pinch = place && { place, apart, zoom: this.factor(), begun: false };
      },
      { signal, passive: false },
    );
    this.desk.addEventListener(
      "touchmove",
      (event) => {
        if (!this.pinch || event.targetTouches.length < 2) return;
        if (event.cancelable) event.preventDefault();
        const now = this.pinch;
        const { apart, middle } = between(event.targetTouches);
        if (!now.begun && Math.abs(apart - now.apart) >= PINCH) Object.assign(now, { begun: true, apart });
        const place = { ...now.place, atX: middle.x, atY: middle.y };
        this.next(() => (now.begun ? this.zoomTo(bounded((now.zoom * apart) / now.apart), place) : this.put(place)));
      },
      { signal, passive: false },
    );
    this.desk.addEventListener("touchend", lift, { signal });
    this.desk.addEventListener("touchcancel", lift, { signal });
  }

  /** Safari reports a trackpad pinched with events of its own; on a touch screen they come beside the touches. */
  private followSafari(signal: AbortSignal): void {
    type Gesture = UIEvent & { scale: number; clientX: number; clientY: number };
    let pinch: { place: Place; zoom: number } | null = null;
    const listen = (name: string, heard: (event: Gesture) => void) =>
      this.desk.parentElement!.addEventListener(
        name,
        (event) => {
          event.preventDefault();
          if (!this.pinch) heard(event as Gesture);
        },
        { signal, passive: false },
      );
    listen("gesturestart", ({ clientX, clientY }) => {
      const place = this.point(this.at({ x: clientX, y: clientY }));
      pinch = place && { place, zoom: this.factor() };
    });
    listen("gesturechange", ({ scale }) => {
      const now = pinch;
      if (now) this.next(() => this.zoomTo(bounded(now.zoom * scale), now.place));
    });
    listen("gestureend", () => {
      pinch = null;
    });
  }
}
