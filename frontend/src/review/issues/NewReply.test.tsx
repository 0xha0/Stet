import { act, render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { NewReply } from "./NewReply";

test("the sign of a new reply stays until the reply was in view", () => {
  let look = (_: { isIntersecting: boolean }[]) => {};
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      constructor(seen: typeof look) {
        look = seen;
      }
      observe() {}
      disconnect() {}
    },
  );
  const reply = document.createElement("div");
  const sign = (seq: number) => <NewReply seq={seq} place={() => reply} covered={() => 0} />;
  const { rerender } = render(sign(1));
  const shown = () => screen.queryByRole("button", { name: "New reply" }) !== null;
  expect(shown()).toBe(false);
  rerender(sign(2));
  act(() => look([{ isIntersecting: false }]));
  expect(shown()).toBe(true);
  act(() => look([{ isIntersecting: true }]));
  expect(shown()).toBe(false);
  rerender(sign(3));
  expect(shown()).toBe(true);
});
