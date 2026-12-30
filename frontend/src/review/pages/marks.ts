// What lies on each page, worked out from the view without a DOM.

import { clamp } from "../../shared/clamp";
import type { Badge, Issue, LooseMark, MarkRect, Rect, View } from "../../shared/types";

export interface IssueMarks extends Pick<Issue, "n" | "turn"> {
  /** it has a reply the author has not opened */
  news: boolean;
  rects: MarkRect[];
  badges: Badge[];
}
export interface PageMarks {
  issues: IssueMarks[];
  loose: Pick<LooseMark, "key" | "rects">[];
}

/** The marks of every page, the first page first, in the order in which they lie over one another. */
export function marksByPage(
  { pages, issues, unassigned }: Pick<View, "pages" | "issues" | "unassigned">,
  news: ReadonlySet<number>,
): PageMarks[] {
  return pages.map((_, i) => {
    const here = <T extends { p: number }>(items: T[]) => items.filter(({ p }) => p === i + 1);
    return {
      issues: issues
        .map(({ n, turn, rects, badges }) => ({ n, turn, news: news.has(n), rects: here(rects), badges: here(badges) }))
        .filter(({ rects, badges }) => rects.length || badges.length),
      loose: unassigned.map(({ key, rects }) => ({ key, rects: here(rects) })).filter(({ rects }) => rects.length),
    };
  });
}

/** Pixels between the middles of two numbers, so that each can be read and hit. */
const APART = 24;

/** Numbers that would touch, one below the other around the mean of their places. `sum`: where the first number of the
 * margin would stand for each of them, added up. */
interface Stack {
  sum: number;
  count: number;
}
const mean = ({ sum, count }: Stack) => sum / count;

/** The numbers that stand in one margin, for each margin. */
function byMargin(badges: Badge[], width: number): Badge[][] {
  const margins: Badge[][] = [];
  for (const badge of badges.toSorted((a, b) => a.x - b.x)) {
    const margin = margins.at(-1);
    if (margin && (badge.x - margin.at(-1)!.x) * width < APART) margin.push(badge);
    else margins.push([badge]);
  }
  return margins;
}

/** How many pixels up or down the numbers of a page of this size move, so that none lies on another. Numbers in one
 * margin keep their order and stay as near to their lines as the others allow. */
export function spread(badges: Badge[], width: number, height: number): Map<Badge, number> {
  const moves = new Map<Badge, number>();
  for (const margin of byMargin(badges, width)) {
    margin.sort((a, b) => a.y - b.y);
    const stacks: Stack[] = [];
    margin.forEach((badge, i) => {
      let stack: Stack = { sum: badge.y * height - i * APART, count: 1 };
      while (stacks.length && mean(stacks.at(-1)!) > mean(stack)) {
        const above = stacks.pop()!;
        stack = { sum: above.sum + stack.sum, count: above.count + stack.count };
      }
      stacks.push(stack);
    });
    const highest = APART / 2;
    const lowest = Math.max(highest, height - APART / 2 - (margin.length - 1) * APART);
    const tops = stacks.flatMap((stack) => Array<number>(stack.count).fill(clamp(mean(stack), highest, lowest)));
    margin.forEach((badge, i) => {
      moves.set(badge, tops[i] + i * APART - badge.y * height);
    });
  }
  return moves;
}

const percent = (share: number) => `${share * 100}%`;
export const spot = ({ x, y }: Omit<Badge, "p">) => ({ left: percent(x), top: percent(y) });
export const area = ({ x, y, w, h }: Omit<Rect, "p">) => ({
  left: percent(x),
  top: percent(y),
  width: percent(w),
  height: percent(h),
});
