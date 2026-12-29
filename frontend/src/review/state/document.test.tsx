// The page follows the document, whatever the service answers in between.
import { expect, test, vi } from "vitest";
import { issue, view } from "../fake-service";
import { cards, open, pass, problem } from "../test-page";

test("a document that is gone for a moment is shown again", async () => {
  const service = await open(view([issue(1)]));
  service.missing = true;
  await pass(3100);
  expect(problem()).toContain("no document at this address");
  service.missing = false;
  service.view = view([issue(1), issue(2)], { events: 2 });
  await pass(3100);
  expect(problem()).toBe("");
  expect(cards()).toEqual([1, 2]);
});

test("a document that cannot be read says why, until it can", async () => {
  const service = await open(view([issue(1)]));
  service.unreadable = "events.jsonl is damaged";
  await pass(3100);
  expect(problem()).toBe("events.jsonl is damaged");
  service.unreadable = "";
  await pass(3100);
  expect(problem()).toBe("");
});

test("a fault of the page is logged, not taken for a service that is gone", async () => {
  await open(view([issue(1)]));
  const logged = vi.spyOn(console, "error").mockImplementation(() => {});
  const service = fetch;
  vi.stubGlobal("fetch", async () => new Response("<html>"));
  await pass(3100);
  expect(logged).toHaveBeenCalledOnce();
  expect(problem()).toBe("");
  vi.stubGlobal("fetch", service);
  await pass(3100);
  expect(logged).toHaveBeenCalledOnce();
});
