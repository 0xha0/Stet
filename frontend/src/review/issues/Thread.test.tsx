import { fireEvent, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import type { Entry } from "../../shared/types";
import { entry, issue, view } from "../fake-service";
import { button, key, open, opened, press } from "../test-page";

const openThread = async (...entries: Entry[]) => {
  const service = await open(view([issue(1, { entries })], { version: 4 }));
  await key("j");
  return service;
};
const said = (text: string) => entry({ actor: "user", decision: "fix", text });

test("only the latest reply can be taken back, and only by the one who wrote it", async () => {
  await openThread(said("first"), entry(), said("second"));
  const [only, ...others] = screen.getAllByRole("button", { name: "Take back" });
  expect(others).toEqual([]);
  expect(only.closest("[data-reply]")!.textContent).toContain("second");
});

test("a reply that the assistant has answered cannot be taken back", async () => {
  await openThread(said("first"), entry());
  expect(screen.queryByRole("button", { name: "Take back" })).toBeNull();
});

test("the changes of a reply are those since the version of the reply before", async () => {
  const service = await openThread(entry({ version: 1 }), entry({ version: 1 }), entry({ version: 3 }));
  await press("Changes"); // there is one such button
  expect(service.diffs).toEqual([{ a: "1", b: "3", file: "main.tex" }]);
  expect(screen.getByRole("dialog").textContent).toContain("Version 1 → 3 · main.tex");
});

test("a long reply that was superseded is opened where it stands", async () => {
  const long = "word ".repeat(40);
  await openThread(entry({ text: long }), said("no"), entry({ text: long }));
  const [first, , last] = opened().querySelectorAll("[data-reply]");
  expect(first.contains(button("Show all"))).toBe(true);
  expect(last.querySelector("button")).toBeNull();
  fireEvent.click(button("Show all"));
  expect(screen.queryByRole("button", { name: "Show all" })).toBeNull();
});
