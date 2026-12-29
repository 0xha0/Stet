import { fireEvent, render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { SearchField } from "./Field";

test("Enter and Escape that belong to an input method neither search nor close", () => {
  const onEnter = vi.fn();
  const onClose = vi.fn();
  render(
    <SearchField value="" label="Search" hint="" closeLabel="Close" onChange={() => {}} {...{ onEnter, onClose }} />,
  );
  const field = screen.getByRole("searchbox");
  fireEvent.keyDown(field, { key: "Enter", isComposing: true });
  fireEvent.keyDown(field, { key: "Escape", isComposing: true });
  fireEvent.keyDown(field, { key: "Enter", keyCode: 229 }); // how Safari ends a composition
  expect([onEnter, onClose].map(({ mock }) => mock.calls.length)).toEqual([0, 0]);
  fireEvent.keyDown(field, { key: "Enter", keyCode: 13 });
  fireEvent.keyDown(field, { key: "Escape", keyCode: 27 });
  expect([onEnter, onClose].map(({ mock }) => mock.calls.length)).toEqual([1, 1]);
});
