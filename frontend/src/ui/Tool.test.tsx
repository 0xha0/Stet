import { act, fireEvent, render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { ToolSelect } from "./Tool";

test("a choice is handed on, and goes back when it could not be made", async () => {
  const onPick = vi.fn(async (_: string) => {});
  render(<ToolSelect icon="globe" label="Language" options={LANGUAGES} value="en" onPick={onPick} />);
  const select = screen.getByRole<HTMLSelectElement>("combobox", { name: "Language" });
  const choose = (value: string) => act(async () => void fireEvent.change(select, { target: { value } }));
  expect([...select.options].map(({ text }) => text)).toEqual(["English", "中文"]);
  await choose("zh");
  expect(onPick).toHaveBeenLastCalledWith("zh");
  expect(select.value).toBe("zh");
  await choose("en");
  onPick.mockRejectedValueOnce(new Error("unreachable"));
  await choose("zh");
  expect(select.value).toBe("en");
});
