import { type KeyboardEvent, type PointerEvent, useEffect, useLayoutEffect, useRef, useState } from "react";
import { clamp } from "../shared/clamp";
import { cx } from "../shared/cx";
import { t } from "../shared/i18n";
import { recall, remember } from "../shared/prefs";
import styles from "./Split.module.css";

const NARROW = "(max-width: 640px)";
const STEPS: Record<string, number> = { ArrowLeft: -2, ArrowUp: -2, ArrowRight: 2, ArrowDown: 2 };

/** How much of the page area the pages take, in percent: side by side with the list, and above it. */
interface Shares {
  split: number;
  "split-v": number;
}
const USUAL: Shares = { split: 56, "split-v": 45 };
const LEAST = 20;
const MOST = 80;
const within = (share: number) => clamp(Math.round(share), LEAST, MOST);
const kept = (key: keyof Shares) => within(Number(recall(key)) || USUAL[key]);

/** The divider between the pages and the list. It tells the element around it the shares, as `--split` and `--split-v`,
 * and keeps them. */
export function Split() {
  const [stacked, setStacked] = useState(() => matchMedia(NARROW).matches);
  const [dragged, setDragged] = useState(false);
  const [shares, setShares] = useState<Shares>(() => ({ split: kept("split"), "split-v": kept("split-v") }));
  const key = stacked ? "split-v" : "split";
  const bar = useRef<HTMLDivElement>(null);

  const set = (share: number) => {
    const value = within(share);
    setShares((before) => ({ ...before, [key]: value }));
    remember(key, value);
  };
  useLayoutEffect(() => {
    for (const [name, value] of Object.entries(shares))
      bar.current!.parentElement!.style.setProperty(`--${name}`, `${value}%`);
  }, [shares]);
  useEffect(() => {
    const query = matchMedia(NARROW);
    const turn = () => setStacked(query.matches);
    query.addEventListener("change", turn);
    return () => query.removeEventListener("change", turn);
  }, []);

  /** What the pages would take with the divider at a point of the window, in percent. */
  const share = (x: number, y: number) => {
    const box = bar.current!.parentElement!.getBoundingClientRect();
    return stacked ? (100 * (y - box.top)) / box.height : (100 * (x - box.left)) / box.width;
  };
  const press = (down: PointerEvent) => {
    if (down.button) return; // the menu button opens a menu
    const move = (event: globalThis.PointerEvent) => set(share(event.clientX, event.clientY));
    down.preventDefault();
    setDragged(true);
    const over = new AbortController();
    const { signal } = over;
    const end = () => {
      setDragged(false);
      over.abort();
    };
    addEventListener("pointermove", move, { signal });
    addEventListener("pointerup", end, { signal });
    addEventListener("pointercancel", end, { signal });
  };
  const nudge = (event: KeyboardEvent) => {
    const step = STEPS[event.key];
    const { left, right, top, bottom } = bar.current!.getBoundingClientRect();
    if (!step) return;
    event.preventDefault();
    set(share((left + right) / 2, (top + bottom) / 2) + step);
  };
  return (
    <div
      ref={bar}
      className={cx(styles.split, stacked && styles.stacked, dragged && styles.dragged)}
      role="separator"
      aria-label={t("review.split")}
      aria-orientation={stacked ? "horizontal" : "vertical"}
      aria-valuenow={shares[key]}
      aria-valuemin={LEAST}
      aria-valuemax={MOST}
      tabIndex={0}
      onPointerDown={press}
      onKeyDown={nudge}
    />
  );
}
