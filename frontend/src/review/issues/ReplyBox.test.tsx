import { fireEvent, render, screen } from "@testing-library/react";
import { createRef } from "react";
import { expect, test, vi } from "vitest";
import type { Issue } from "../../shared/types";
import { ASK, issue } from "../fake-service";
import type { ReplyState } from "../state/model";
import { ReplyBox } from "./ReplyBox";

const REST: ReplyState = { writing: true, saved: null, offline: false, busy: false, sending: null, refused: "" };

function open(over: Partial<Issue> = {}, state: Partial<ReplyState> = {}) {
  const send = vi.fn();
  const none = () => {};
  const actions = { write: none, enter: none, type: none, store: none, remove: none, send };
  const field = createRef<HTMLTextAreaElement>();
  const box = (now: Partial<ReplyState>) => (
    <ReplyBox issue={issue(1, over)} {...REST} {...now} actions={actions} field={field} />
  );
  const { rerender } = render(box(state));
  return { send, field: screen.getByRole("textbox"), update: (now: Partial<ReplyState>) => rerender(box(now)) };
}

test("Ctrl+Enter that ends a word of an input method sends nothing", () => {
  const { send, field } = open({ draft: "shorter" });
  fireEvent.keyDown(field, { key: "Enter", ctrlKey: true, isComposing: true });
  fireEvent.keyDown(field, { key: "Enter", ctrlKey: true, keyCode: 229 });
  expect(send).not.toHaveBeenCalled();
  fireEvent.keyDown(field, { key: "Enter", ctrlKey: true });
  expect(send).toHaveBeenCalledExactlyOnceWith(1, { decision: "fix" });
});

test("the buttons are off while the service cannot be reached", () => {
  const { send, update } = open({ draft: "shorter", ask: ASK }, { offline: true });
  const buttons = () => screen.getAllByRole<HTMLButtonElement>("button");
  expect(buttons().map(({ textContent, disabled }) => [textContent, disabled])).toEqual([
    ["1DeleteRecommended · shorter", true],
    ["2Keep", true],
    ["Change", true],
    ["Discuss", true],
    ["Hold", true],
  ]);
  update({ offline: false });
  expect(buttons().some(({ disabled }) => disabled)).toBe(false);
  fireEvent.click(screen.getByRole("button", { name: /Keep/ }));
  expect(send).toHaveBeenCalledExactlyOnceWith(1, { decision: "pick", pick: "Keep" });
});

test("the cursor comes back into the box when the reply was refused, unless the author is elsewhere", () => {
  const { field, update } = open({ draft: "shorter" }, { busy: true, sending: { decision: "fix" } });
  expect(document.activeElement).toBe(document.body);
  update({ refused: "no room" });
  expect(document.activeElement).toBe(field);
  expect(screen.getByText("Not sent; your text is still here. no room")).toBeTruthy();
  const change = screen.getByRole("button", { name: "Change" });
  change.focus();
  update({ refused: "still no room" });
  expect(document.activeElement).toBe(change);
});
