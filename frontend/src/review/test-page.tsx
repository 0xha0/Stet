// The review page for a test: opens it on the fake service, and does what an author does there. The clock moves only by
// what `pass` lets go by.
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, vi } from "vitest";
import type { BuiltView } from "../shared/types";
import { fakeService } from "./fake-service";
import ReviewPage from "./ReviewPage";

beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  vi.useFakeTimers();
});
afterEach(() => vi.useRealTimers());

export const pass = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));

export async function open(first: BuiltView) {
  const service = fakeService(first);
  render(<ReviewPage slug="paper" />);
  await pass(1);
  return service;
}

export const key = async (name: string, more = {}) => {
  fireEvent.keyDown(document.activeElement ?? document.body, { key: name, ...more });
  await pass(1);
};

/** The numbers of the issues in the list. */
export const cards = () =>
  [...document.querySelectorAll<HTMLElement>("aside article")].map((card) => Number(card.dataset.n));
export const card = (n: number) => document.querySelector<HTMLElement>(`article[data-n="${n}"]`)!;

/** The open issue, with its reply box and buttons. */
export const opened = () => document.querySelector<HTMLElement>("article:has([aria-expanded=true])")!;
export const field = () => opened().querySelector("textarea")!;
export const button = (name: string | RegExp) =>
  within(opened()).getByRole<HTMLButtonElement>("button", { name, hidden: true });
export const press = async (name: string | RegExp) => {
  fireEvent.click(button(name));
  await pass(1);
};
export const write = (text: string) => {
  field().focus();
  fireEvent.change(field(), { target: { value: text } });
};

/** Click the title of an issue in the list. */
export const pick = async (n: number) => {
  fireEvent.click(card(n).querySelector("h2")!);
  await pass(1);
};

/** What the page says went wrong, or "". */
export const problem = () => screen.queryByRole("alert")?.textContent ?? "";
export const toast = () => screen.getByRole("status").textContent;
