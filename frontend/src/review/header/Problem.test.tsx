import { fireEvent, render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { Problem } from "./Problem";

test("a problem is closed by the author; one that lasts is not", () => {
  const onClose = vi.fn();
  const { rerender } = render(<Problem text="Not updated." detail="line 3" onClose={onClose} />);
  expect(document.querySelector("details pre")!.textContent).toBe("line 3");
  fireEvent.click(screen.getByRole("button", { name: "Close" }));
  expect(onClose).toHaveBeenCalledOnce();
  rerender(<Problem text="Gone." />);
  expect(screen.queryByRole("button")).toBeNull();
  expect(document.querySelector("details")).toBeNull();
});
