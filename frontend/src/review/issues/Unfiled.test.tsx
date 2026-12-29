import { fireEvent, render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import type { LooseMark } from "../../shared/types";
import { Unfiled } from "./Unfiled";

const mark = (line: number, over: Partial<LooseMark> = {}): LooseMark => ({
  key: `main.tex:${line}`,
  file: "main.tex",
  line,
  macro: "new",
  label: "",
  role: "added",
  text: `text ${line}`,
  rects: [],
  page: 1,
  ...over,
});

test("lists the marks without an issue, and a click shows one on its page", () => {
  const marks = [mark(3), mark(9, { label: "R2" })];
  const onPick = vi.fn();
  const picked = vi.fn();
  render(<Unfiled marks={marks} open shown="main.tex:9" onOpen={() => {}} onPick={onPick} ref={picked} />);
  expect(document.querySelector("summary")!.textContent).toContain("2");
  const rows = screen.getAllByRole("button");
  expect(rows.map(({ textContent }) => textContent)).toEqual(["text 3new · main.tex:3", "text 9R2 · main.tex:9"]);
  expect(rows.map(({ classList }) => classList.contains("shown"))).toEqual([false, true]);
  expect(picked).toHaveBeenCalledExactlyOnceWith(rows[1]);
  fireEvent.click(rows[0]);
  expect(onPick).toHaveBeenCalledExactlyOnceWith(marks[0]);
});

test("tells when the author opens or closes the list", () => {
  const onOpen = vi.fn();
  render(<Unfiled marks={[mark(3)]} open={false} shown={null} onOpen={onOpen} onPick={() => {}} />);
  const list = document.querySelector("details")!;
  list.open = true;
  fireEvent(list, new Event("toggle"));
  expect(onOpen).toHaveBeenLastCalledWith(true);
});
