import { expect, test } from "vitest";
import type { Issue } from "../../shared/types";
import { ASK, issue, view } from "../fake-service";
import { browse, type Choice, merge, sendable } from "./model";

test("merging keeps every part that did not change", () => {
  const old = view([issue(1), issue(2)]);
  const next = structuredClone(old);
  next.issues[1].title = "Changed";
  next.events = 2;
  const merged = merge(old, next);
  expect(merged.issues[0]).toBe(old.issues[0]);
  expect(merged.issues[1].title).toBe("Changed");
  expect(merged.pages).toBe(old.pages);
  expect(merge(old, structuredClone(old)).issues).toBe(old.issues);
});

test("an issue removed is gone after merging", () => {
  const old = view([issue(1), issue(2)]);
  expect(merge(old, { ...old, issues: [structuredClone(old.issues[0])] }).issues).toHaveLength(1);
});

const see = (issues: Issue[], choice: Partial<Choice>) => {
  const { counts, found, listed, at, before, after } = browse(issues, {
    filter: "user",
    query: null,
    focus: null,
    last: null,
    read: { all: 0 },
    ...choice,
  });
  const numbers = (some: Issue[]) => some.map(({ n }) => n);
  return { counts, found: numbers(found), listed: numbers(listed), at, beside: [before?.n, after?.n] };
};

test("the open issue is listed under every filter", () => {
  const issues = [issue(1), issue(2, { turn: "closed" })];
  expect(see(issues, { focus: 2 })).toMatchObject({ found: [1], listed: [1, 2], at: -1 });
  expect(see(issues, {})).toMatchObject({ found: [1], listed: [1], at: -1 });
});

test("the counts follow the search, not the filter", () => {
  const issues = [issue(1), issue(2, { turn: "closed" }), issue(3, { turn: "closed", title: "Bound" })];
  expect(see(issues, {}).counts).toEqual({ all: 3, user: 1, agent: 0, hold: 0, closed: 2 });
  expect(see(issues, { query: "bound" })).toMatchObject({ counts: { all: 1, user: 0, closed: 1 }, found: [] });
});

test("a step goes on from the open issue, or from the one that was open last", () => {
  const issues = [issue(1), issue(2), issue(3, { turn: "closed" }), issue(4)];
  expect(see(issues, { focus: 1 }).beside).toEqual([undefined, 2]);
  expect(see(issues, { focus: 2 }).beside).toEqual([1, 4]);
  expect(see(issues, { focus: 4 }).beside).toEqual([2, undefined]);
  expect(see(issues, { last: 3 }).beside).toEqual([2, 4]);
  expect(see(issues, { last: 4 }).beside).toEqual([2, 4]);
  expect(see(issues, {}).beside).toEqual([1, 1]);
  expect(see([], {}).beside).toEqual([undefined, undefined]);
});

test("what can be sent depends on where the issue stands and on what is written", () => {
  const can = (over: Partial<Issue>, writing = false) => {
    const { picks, verdicts, lead } = sendable(issue(1, over), writing);
    return [picks.length, verdicts.join(" "), lead];
  };
  expect(can({})).toEqual([0, "ok hold", "ok"]);
  expect(can({ draft: "shorter" })).toEqual([0, "fix talk ok hold", "fix"]);
  expect(can({ draft: " " })).toEqual([0, "ok hold", "ok"]);
  expect(can({ turn: "hold" })).toEqual([0, "ok", "ok"]);
  expect(can({ ask: ASK })).toEqual([2, "hold", null]);
  expect(can({ opened_by: "user", entries: [] })).toEqual([0, "hold", null]);
  expect(can({ turn: "agent" })).toEqual([0, "", null]);
  expect(can({ turn: "agent" }, true)).toEqual([0, "ok hold", "ok"]);
  expect(can({ turn: "closed" }, true)).toEqual([0, "", null]);
  expect(can({ turn: "closed", draft: "no" })).toEqual([0, "fix talk", "fix"]);
});
