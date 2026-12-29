// What the author typed is kept until the service has it.
import { fireEvent, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { issue, view } from "../fake-service";
import { field, key, open, opened, pass, press, problem, write } from "../test-page";

test("a text that went out with a refused reply is stored, and stays through a new view", async () => {
  const service = await open(view([issue(1), issue(2)]));
  await key("j");
  write("shorter");
  service.refuse = "no room";
  await press("Change");
  expect(opened().textContent).toContain("no room");
  field().blur();
  service.answer(2, "More.");
  await pass(3100);
  expect(field().value).toBe("shorter");
  expect(service.sent("draft")).toEqual([{ n: 1, text: "shorter" }]);
});

test("a text whose save failed is handed over when the page closes", async () => {
  const service = await open(view([issue(1)]));
  await key("j");
  service.refuse = "disk full";
  write("half");
  await pass(600);
  expect(service.sent("draft")).toEqual([]);
  const asked = vi.spyOn(globalThis, "fetch");
  fireEvent(window, new Event("pagehide"));
  expect(service.sent("draft")).toEqual([{ n: 1, text: "half" }]);
  // the browser ends every other request with the page
  expect(asked).toHaveBeenCalledExactlyOnceWith("/p/paper/draft", expect.objectContaining({ keepalive: true }));
});

test("a text whose save failed is not stored again while it goes out with a reply", async () => {
  const service = await open(view([issue(1)]));
  await key("j");
  service.refuse = "disk full";
  write("shorter");
  await pass(600);
  service.wait = 4000;
  await press("Change");
  await pass(9000);
  expect(service.sent("post")).toHaveLength(1);
  expect(service.sent("draft")).toEqual([]);
});

test("the latest text arrives last, however long an earlier one is on its way", async () => {
  const service = await open(view([issue(1)]));
  await key("j");
  service.wait = 1000;
  write("a");
  await pass(600);
  service.wait = 0;
  write("ab");
  await pass(2000);
  expect(service.sent("draft").map(({ text }) => text)).toEqual(["a", "ab"]);
  expect(opened().textContent).toContain("Draft saved");
});

/** The first issue with a reply that was sent, and a text begun since. */
async function answeredAndBegun() {
  const service = await open(view([issue(1), issue(2)]));
  fireEvent.click(screen.getByRole("button", { name: /^2\s*All$/ }));
  await key("j");
  write("first");
  await press("Change");
  await key("c");
  write("second");
  return service;
}

test("the box takes no text while a reply is taken back, and has all of it afterwards", async () => {
  const service = await answeredAndBegun();
  service.wait = 300;
  await press("Take back");
  expect(field().closest("[inert]")).not.toBeNull();
  await pass(5000);
  expect(field().closest("[inert]")).toBeNull();
  expect(field().value).toBe("first\n\nsecond");
  expect(service.view.issues[0].draft).toBe("first\n\nsecond");
});

test("a reply is not taken back while the text begun since cannot be stored", async () => {
  const service = await answeredAndBegun();
  service.refuse = "disk full";
  await press("Take back");
  expect(problem()).toContain("disk full");
  expect(service.sent("retract")).toEqual([]);
  expect(field().value).toBe("second");
});
