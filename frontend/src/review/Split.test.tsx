import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { Split } from "./Split";

beforeEach(() => {
  localStorage.clear();
  // the area is 1000 pixels wide, the divider lies at 560
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element) {
    return this.tagName === "MAIN" ? new DOMRect(0, 0, 1000, 500) : new DOMRect(560, 0, 0, 500);
  });
});

function open() {
  render(
    <main>
      <Split />
    </main>,
  );
  const divider = screen.getByRole("separator");
  const share = () => {
    const told = screen.getByRole("main").style.getPropertyValue("--split");
    expect(divider.getAttribute("aria-valuenow")).toBe(told.replace("%", ""));
    return told;
  };
  return { divider, share };
}

test("the place of the divider is there again on the next visit", () => {
  localStorage.setItem("stet-split", "40");
  expect(open().share()).toBe("40%");
});

test("a kept place that is no number is the usual one", () => {
  localStorage.setItem("stet-split", "wide");
  expect(open().share()).toBe("56%");
});

test("the divider follows the main button and the arrow keys, and stops before a side disappears", () => {
  const { divider, share } = open();
  fireEvent.pointerDown(divider, { button: 2 });
  fireEvent.pointerMove(window, { clientX: 300 });
  expect(share()).toBe("56%");
  fireEvent.keyDown(divider, { key: "ArrowRight" });
  expect(share()).toBe("58%");
  fireEvent.pointerDown(divider, { button: 0 });
  fireEvent.pointerMove(window, { clientX: 300 });
  expect(share()).toBe("30%");
  fireEvent.pointerMove(window, { clientX: 5 });
  fireEvent.pointerUp(window);
  fireEvent.pointerMove(window, { clientX: 700 });
  expect(share()).toBe("20%");
  expect(localStorage.getItem("stet-split")).toBe("20");
});
