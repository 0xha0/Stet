import { fireEvent, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import type { Handover } from "../../shared/types";
import { entry, issue, view } from "../fake-service";
import { handing } from "../state/model";
import { key, open, pass, problem } from "../test-page";

const button = (name: string) => screen.queryByRole("button", { name });
const click = async (name: string) => {
  fireEvent.click(button(name)!);
  await pass(1);
};
const said = (n: number) => issue(n, { turn: "agent", entries: [entry({ actor: "user", decision: "fix" })] });

test("replies are collected until the author hands them over", async () => {
  const service = await open(view([issue(1), issue(2)]));
  service.listening = true;
  await pass(4000);
  expect(document.body.textContent).toContain("The assistant waits for your replies");
  expect(button("Hand over")).toBeNull();
  await key("j");
  await key("c");
  fireEvent.change(document.activeElement!, { target: { value: "shorter" } });
  await key("Enter", { metaKey: true });
  expect(document.body.textContent).toContain("1 reply not handed over");
  expect(service.sent("handover")).toEqual([]);
  await click("Hand over");
  expect(service.sent("handover")).toEqual([{}]);
  expect(button("Hand over")).toBeNull();
  expect(document.body.textContent).toContain("Handed over");
});

test("live, there is nothing to hand over", async () => {
  const service = await open(view([said(1), issue(2)]));
  service.listening = true;
  await click("Live");
  expect(service.sent("live")).toEqual([{ on: true }]);
  expect(button("Live")!.getAttribute("aria-pressed")).toBe("true");
  expect(button("Hand over")).toBeNull();
  await click("Together");
  expect(service.sent("live").at(-1)).toEqual({ on: false });
  expect(button("Hand over")).toBeTruthy();
});

test("the message to copy is there only while no assistant waits", async () => {
  const service = await open(view([said(1)]));
  const prompt = () => document.body.textContent!.includes("Use Stet to work through");
  expect(prompt()).toBe(true);
  service.listening = true;
  await pass(4000);
  expect(prompt()).toBe(false);
});

test("the author learns that a reply was not handed over", async () => {
  const service = await open(view([said(1)]));
  service.refuse = "disk full";
  await click("Hand over");
  expect(problem()).toContain("The assistant was not told.");
  expect(button("Hand over")).toBeTruthy();
});

test.each<[string, Partial<Handover>, string, number, boolean]>([
  ["nothing waits", { listening: true }, "listening", 0, true],
  ["nothing waits, and nobody is there", {}, "none", 0, false],
  ["collected", { unsent: 2, listening: true }, "unsent", 2, true],
  ["more, while the assistant works", { unsent: 1, working: 1 }, "unsent", 1, true],
  ["handed over", { coming: 2, listening: true }, "sent", 2, true],
  ["handed over, and nobody is there", { coming: 2 }, "away", 2, false],
  ["handed over while the assistant works", { coming: 1, working: 1 }, "busy", 1, true],
  ["fetched", { working: 2 }, "working", 2, true],
  ["fetched and not answered", { working: 1, listening: true }, "left", 1, true],
])("what the page says: %s", (_, told, stage, n, comes) => {
  const nothing = { live: false, unsent: 0, coming: 0, working: 0, listening: false };
  expect(handing({ ...nothing, ...told }, [])).toMatchObject({ stage, n, comes });
});
