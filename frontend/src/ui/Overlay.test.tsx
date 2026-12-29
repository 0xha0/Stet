import { render, screen } from "@testing-library/react";
import { createRef } from "react";
import { expect, test } from "vitest";
import { Dialog } from "./Overlay";

test("a dialog is named by its title", () => {
  const dialog = createRef<HTMLDialogElement>();
  render(
    <Dialog title="Version 1 → 2" ref={dialog}>
      text
    </Dialog>,
  );
  dialog.current!.showModal();
  expect(screen.getByRole("dialog", { name: "Version 1 → 2" })).toBe(dialog.current);
});
