import { expect, test } from "vitest";
import type { Badge } from "../../shared/types";
import { spread } from "./marks";
import { bounded, readZoom, sources, stepped, wheelFactor } from "./zoom";

test("steps go up and down by a quarter and stop at the ends", () => {
  expect(stepped(1, 1)).toBe(1.25);
  expect(stepped(stepped(1, 1), -1)).toBe(1);
  expect([stepped(3.9, 1), stepped(0.26, -1), stepped(0.16, 1), bounded(9)]).toEqual([4, 0.25, 0.25, 4]);
});

test("one event of the wheel changes the size by a step at most", () => {
  expect(wheelFactor({ deltaY: -10, deltaMode: 0 })).toBeCloseTo(1.105, 3);
  expect(wheelFactor({ deltaY: -10, deltaMode: 0 }) * wheelFactor({ deltaY: 10, deltaMode: 0 })).toBeCloseTo(1);
  expect(wheelFactor({ deltaY: 120, deltaMode: 0 })).toBe(0.8);
  expect(wheelFactor({ deltaY: -3, deltaMode: 1 })).toBe(1.25);
});

test("the browser is told how wide each image of a page is", () => {
  expect(sources("/p-1.png?v=a", 612, [150, 300, 450])).toBe(
    "/p-1.png?v=a 1275w, /p-1.png?v=a&dpi=300 2550w, /p-1.png?v=a&dpi=450 3825w",
  );
});

test("a remembered size counts only if it is one", () => {
  expect(["", "1.5", "99", "-1", "fit"].map(readZoom)).toEqual([null, 1.5, 4, null, null]);
});

test("numbers that would lie on one another move apart and keep their order", () => {
  const at = (x: number, y: number): Badge => ({ p: 1, x, y });
  const badges = [at(0.05, 0.5), at(0.06, 0.51), at(0.05, 0.9), at(0.95, 0.5), at(0.05, 0.52)];
  const moves = spread(badges, 400, 500);
  const now = badges.map((badge) => badge.y * 500 + moves.get(badge)!);
  expect(now).toEqual([231, 255, 450, 250, 279]); // a stack around 255, the others where they were
  const atTheEdge = spread([at(0.05, 0), at(0.05, 0.01)], 400, 500);
  expect([...atTheEdge.values()].map(Math.round)).toEqual([12, 31]); // not beyond it
});
