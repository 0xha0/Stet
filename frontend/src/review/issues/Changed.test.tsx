import { screen } from "@testing-library/react";
import { expect, test } from "vitest";
import type { Issue } from "../../shared/types";
import { entry, issue, view } from "../fake-service";
import { key, open, opened, press } from "../test-page";

/** An issue confirmed in version 2, whose text changed since. */
const openChanged = async (version: number, over: Partial<Issue> = {}) => {
  const verdict = entry({ actor: "user", decision: "ok", text: "", version: 2 });
  const changed = issue(1, { changed: true, verdict, entries: [entry({ version: 2 }), verdict], ...over });
  const service = await open(view([changed], { version }));
  await key("j");
  return service;
};
const shown = () => opened().querySelector("[data-changed]")!;

test("a text that changed since it was confirmed shows how, and the whole file on request", async () => {
  const service = await openChanged(4);
  expect(shown().textContent).toContain("This text changed after you confirmed it.");
  expect(service.diffs).toEqual([{ a: "2", b: "4", issue: "1" }]);
  const lines = [...shown().querySelectorAll("pre > div")].map(({ textContent }) => textContent);
  expect(lines.slice(-2)).toEqual(["-old text", "+new text"]);
  expect(lines.some((line) => line!.startsWith("@@"))).toBe(false);
  await press("Changes in the whole file");
  expect(service.diffs.at(-1)).toEqual({ a: "2", b: "4", file: "main.tex" });
  expect(screen.getByRole("dialog").textContent).toContain("Version 2 → 4");
});

test("without a newer version there is nothing to compare", async () => {
  const service = await openChanged(2, { lost: true });
  expect(shown().textContent).toContain("the marked text is gone");
  expect(shown().querySelector("button, pre")).toBeNull();
  expect(service.diffs).toEqual([]);
});
