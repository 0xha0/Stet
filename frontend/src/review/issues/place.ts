// What the author sees of the list, and how it stays or gets where they look. Works on the elements the cards hand out.
import { clamp } from "../../shared/clamp";
import { smooth, TIME } from "../../shared/motion";
import type { ListScreen } from "../state/screen";
import type { CardHandle } from "./IssueCard";
import { slide } from "./motion";

export interface ListParts {
  list: HTMLElement;
  /** where cards that are gone fade out */
  ghosts: HTMLElement;
  /** the cards in their order */
  cards: () => CardHandle[];
  card: (n: number | null) => CardHandle | undefined;
  /** the loose mark that is shown */
  mark: () => HTMLElement | null;
}

const opened = (cards: CardHandle[]) => cards.find(({ open }) => open);

/** What holds its place on the screen when the list changes: the open card, or the first one in view. */
function anchorOf({ list, cards }: ListParts): HTMLElement | undefined {
  const view = list.getBoundingClientRect();
  const all = cards();
  const open = opened(all);
  const seen = ({ element }: CardHandle) => {
    const { top, bottom } = element.getBoundingClientRect();
    return bottom > view.top && top < view.bottom;
  };
  return (open && seen(open) ? open : all.find(seen))?.element;
}

export function listScreen(parts: ListParts): ListScreen {
  const { list, ghosts, cards, card, mark } = parts;
  return {
    hold(how) {
      const top = list.scrollTop;
      const keep = how === "keep";
      const field = keep ? opened(cards())?.open?.field : null;
      const typing = field && field === document.activeElement ? field : null;
      const anchor = keep ? (typing ?? anchorOf(parts)) : null;
      const was = anchor?.getBoundingClientRect().top ?? 0;
      const fade = () => list.animate([{ opacity: 0.3 }, { opacity: 1 }], { duration: TIME.short, easing: "ease-out" });
      const run = how === "fade" ? fade : typing || how === "jump" ? () => {} : slide(list, cards, ghosts);
      return () => {
        list.scrollTop = anchor?.isConnected ? list.scrollTop + anchor.getBoundingClientRect().top - was : top;
        run();
      };
    },
    reveal(n, instant = false) {
      const shown = card(n);
      if (!shown) return;
      // places are taken from the layout, not from the screen, where the card may still be sliding
      const { element, head } = shown;
      const news = shown.open?.news;
      const covered = getComputedStyle(head).position === "sticky" ? head.offsetHeight : 0;
      const room = list.clientHeight;
      const end = element.offsetTop + element.offsetHeight + 12 - room;
      let top = element.offsetTop - 2;
      if (element.offsetHeight <= room) top = clamp(list.scrollTop, Math.min(end, top), top);
      else if (news) {
        const inCard = news.getBoundingClientRect().top - element.getBoundingClientRect().top;
        top = Math.min(end, element.offsetTop + inCard - covered - 10);
      }
      list.scrollTo({ top, behavior: instant ? "auto" : smooth() });
    },
    place: () => list.scrollTop,
    restore: (top) => {
      list.scrollTop = top;
    },
    revealMark: () => mark()?.scrollIntoView({ block: "center", behavior: smooth() }),
    select: (n) => card(n)?.select(),
    write: (n) => card(n)?.open?.field?.focus(),
    writes: (n) => {
      const field = card(n)?.open?.field;
      return Boolean(field) && field === document.activeElement;
    },
  };
}

/** Keep the author's place when the list changes its size: the reply that starts at the top of the view, or fills it,
 * stays there, and `reveal` brings the open card back into view. Returns what ends it. */
export function keepPlace({ list, cards }: ListParts, reveal: (n: number) => void): () => void {
  let top: { node: HTMLElement; at: number } | null = null;
  let width = list.clientWidth;
  let height = list.clientHeight;
  const offset = (node: HTMLElement) => node.getBoundingClientRect().top - list.getBoundingClientRect().top;
  const note = () => {
    if (list.clientWidth !== width || list.clientHeight !== height) return; // this scroll comes from the change of size
    const places = cards()
      .flatMap(({ element, open }) => [element, ...(open?.replies ?? [])])
      .map((node) => ({ node, at: offset(node) }));
    top = places.find(({ at }) => at >= 0 && at < height) ?? places.findLast(({ at }) => at < 0) ?? null;
  };
  const resize = new ResizeObserver(() => {
    if (list.clientWidth === width && list.clientHeight === height) return;
    width = list.clientWidth;
    height = list.clientHeight;
    if (top?.node.isConnected) list.scrollTop += offset(top.node) - Math.min(top.at, height / 2);
    const open = opened(cards());
    if (open && (offset(open.element) > height - 80 || offset(open.element) + open.element.clientHeight < 80))
      reveal(open.n);
    note();
  });
  resize.observe(list);
  list.addEventListener("scroll", note, { passive: true });
  note();
  return () => {
    resize.disconnect();
    list.removeEventListener("scroll", note);
  };
}
