import { fireEvent, render, screen } from "@testing-library/react";
import type { ComponentProps } from "react";
import { expect, test, vi } from "vitest";
import type { UnbuiltView } from "../../shared/types";
import { view } from "../fake-service";
import { Header } from "./Header";

const UNBUILT: UnbuiltView = {
  title: "Paper",
  built: false,
  built_at: null,
  events: 0,
  issues: [],
  unassigned: [],
  pages: [],
};

function open(over: Partial<ComponentProps<typeof Header>>) {
  const actions = { build: vi.fn(), switchLanguage: async () => {} };
  const rest = { stale: false, building: false, original: false, onOriginal: () => {} };
  render(<Header document={UNBUILT} {...rest} {...over} actions={actions} />);
  return actions;
}
const update = () => screen.queryByRole<HTMLButtonElement>("button", { name: /^Updat/ });

test("a document that was never typeset can be typeset", () => {
  const { build } = open({});
  expect(screen.queryByText("The source has changed")).toBeNull();
  fireEvent.click(update()!);
  expect(build).toHaveBeenCalledOnce();
});

test("the pages can be updated when the source has changed, but not twice at a time", () => {
  open({ document: view([]), stale: true, building: true });
  expect(screen.getByText("The source has changed")).toBeTruthy();
  expect([update()!.textContent, update()!.disabled]).toEqual(["Updating…", true]);
});

test("pages that are up to date are not updated", () => {
  open({ document: view([]) });
  expect(update()).toBeNull();
  expect(screen.getByRole("banner").textContent).toContain("Version 1 · updated 01-02 09:00");
});
