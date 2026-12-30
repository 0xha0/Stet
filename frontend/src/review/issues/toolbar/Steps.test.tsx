import { fireEvent, render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { issue } from "../../fake-service";
import { browse } from "../../state/model";
import { Place, Steps } from "./Steps";

const browsed = (focus: number) =>
  browse([issue(1), issue(2), issue(3)], { filter: "user", query: null, focus, last: null, read: { all: 0 } });
const button = (name: string) => screen.getByRole<HTMLButtonElement>("button", { name });

test("up goes to the previous issue and down to the next, as far as there are any", () => {
  const onStep = vi.fn();
  const { rerender } = render(<Steps browsed={browsed(2)} onStep={onStep} />);
  fireEvent.click(button("Previous issue"));
  fireEvent.click(button("Next issue"));
  expect(onStep.mock.calls).toEqual([[-1], [1]]);
  const inactive = () => [button("Previous issue").disabled, button("Next issue").disabled];
  expect(inactive()).toEqual([false, false]);
  rerender(<Steps browsed={browsed(1)} onStep={onStep} />);
  expect(inactive()).toEqual([true, false]);
  rerender(<Steps browsed={browsed(3)} onStep={onStep} />);
  expect(inactive()).toEqual([false, true]);
  rerender(<Steps browsed={null} onStep={onStep} />);
  expect(inactive()).toEqual([true, true]);
});

test("the place of the open issue is told among those found", () => {
  expect(render(<Place browsed={browsed(2)} />).container.textContent).toBe("2 of 3");
});
