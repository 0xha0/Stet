// The arithmetic of the page size, without a DOM.
import { sharperUrl } from "../../shared/api";
import { clamp } from "../../shared/clamp";

/** How large the pages are shown: a factor of their real size, or null to fit the width of the view. */
export type Zoom = number | null;

export const SMALLEST = 0.25;
export const LARGEST = 4;
const STEP = 1.25;

export const bounded = (zoom: number) => clamp(zoom, SMALLEST, LARGEST);
/** One step up or down from a factor. */
export const stepped = (zoom: number, step: 1 | -1) => bounded(zoom * STEP ** step);
/** The width of a page in real size, in CSS pixels; `points` is its width on paper. */
export const realWidth = (points: number) => (points * 96) / 72;

/** What one event of the wheel, or of a trackpad pinched, multiplies the page size with. */
export function wheelFactor({ deltaY, deltaMode }: Pick<WheelEvent, "deltaY" | "deltaMode">): number {
  const pixels = deltaMode ? deltaY * 16 : deltaY;
  return clamp(Math.exp(-pixels / 100), 1 / STEP, STEP);
}

/** The images of a page for the browser to choose from by the width it is shown in and the pixels of the screen. `dpi`:
 * the resolutions there are, the one of the plain image first. */
export function sources(src: string, points: number, dpi: number[]): string {
  const width = (each: number) => `${Math.round((points * each) / 72)}w`;
  return dpi.map((each, i) => `${i ? sharperUrl(src, each) : src} ${width(each)}`).join(", ");
}

/** The remembered page size, if it is one. */
export function readZoom(text: string): Zoom {
  const zoom = Number(text);
  return zoom > 0 ? bounded(zoom) : null;
}
