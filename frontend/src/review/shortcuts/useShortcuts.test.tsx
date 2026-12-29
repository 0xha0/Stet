import { fireEvent, render, screen } from "@testing-library/react";
import { createRef, type Ref } from "react";
import { expect, test, vi } from "vitest";
import { Dialog } from "../../ui/Overlay";
import { issue } from "../fake-service";
import { useShortcuts } from "./useShortcuts";

const actions = {
  undo: vi.fn(),
  leave: vi.fn(),
  find: vi.fn(),
  zoom: vi.fn(),
  step: vi.fn(),
  write: vi.fn(),
  send: vi.fn(),
  busy: () => false,
};
const called = () =>
  Object.entries(actions).flatMap(([name, action]) => ("mock" in action && action.mock.calls.length ? name : []));

function Page({ dialog }: { dialog?: Ref<HTMLDialogElement> }) {
  useShortcuts({ issue: issue(1, { draft: "shorter" }), writing: false, actions });
  return (
    <>
      <textarea />
      <select aria-label="Language" />
      <Dialog title="Changes" ref={dialog ?? null}>
        text
      </Dialog>
    </>
  );
}
const press = (name: string, more = {}) =>
  fireEvent.keyDown(document.activeElement ?? document.body, { key: name, ...more });

test("keys that an input method takes are no shortcuts", () => {
  render(<Page />);
  const field = screen.getByRole("textbox");
  field.focus();
  press("Escape", { isComposing: true });
  expect(document.activeElement).toBe(field);
  field.blur();
  press("y", { keyCode: 229 });
  expect(called()).toEqual([]);
});

test("letters typed at the choice of language choose a language", () => {
  render(<Page />);
  screen.getByRole("combobox").focus();
  for (const name of ["y", "h", "c", "j", "/"]) press(name);
  expect(called()).toEqual([]);
});

test("while a dialog is open the keys are meant for it", () => {
  const dialog = createRef<HTMLDialogElement>();
  render(<Page dialog={dialog} />);
  dialog.current!.showModal();
  for (const name of ["y", "j", "c", "/", "0", "Escape"]) press(name);
  press("z", { metaKey: true });
  expect(called()).toEqual([]);
  dialog.current!.open = false;
  press("y");
  expect(actions.send).toHaveBeenCalledExactlyOnceWith(1, { decision: "ok" });
});

test("a letter with Cmd, Ctrl or Alt belongs to the browser", () => {
  render(<Page />);
  press("c", { metaKey: true });
  press("d", { ctrlKey: true });
  press("y", { altKey: true });
  expect(called()).toEqual([]);
  press("c");
  press("d");
  expect(actions.write.mock.calls).toEqual([[1]]);
  expect(actions.send.mock.calls).toEqual([[1, { decision: "talk" }]]);
});

test("plus makes the pages larger, minus smaller, and zero fits them", () => {
  render(<Page />);
  for (const name of ["+", "=", "-", "0"]) press(name);
  expect(actions.zoom.mock.calls).toEqual([[1], [1], [-1], [0]]);
});
