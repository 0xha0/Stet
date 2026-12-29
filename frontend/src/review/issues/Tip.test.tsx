import { cleanup, fireEvent, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { issue, view } from "../fake-service";
import { cards, open, pass } from "../test-page";

const tip = () => screen.queryByText("Drag a box on a page to comment on what is in it.");

test("the hint about drawing a box goes once a box was drawn", async () => {
  await open(view([issue(1)]));
  expect(tip()).not.toBeNull();
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockReturnValue(new DOMRect(0, 0, 600, 800));
  const mouse = { pointerId: 1, pointerType: "mouse", isPrimary: true };
  fireEvent.pointerDown(document.querySelector("[data-p]")!, { ...mouse, clientX: 60, clientY: 80 });
  fireEvent.pointerMove(window, { ...mouse, clientX: 300, clientY: 400 });
  fireEvent.pointerUp(window, mouse);
  await pass(1);
  expect(cards()).toEqual([1, 2]);
  expect(tip()).toBeNull();
});

test("the hint can be put away, also for the next visit", async () => {
  await open(view([issue(1)]));
  fireEvent.click(screen.getByRole("button", { name: "Got it" }));
  expect(tip()).toBeNull();
  cleanup();
  await open(view([issue(1)]));
  expect(tip()).toBeNull();
});
