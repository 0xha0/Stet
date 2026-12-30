import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { CopyBox } from "./CopyBox";

const writeText = vi.fn<(text: string) => Promise<void>>();
const execCommand = vi.fn<(command: string) => boolean>();
const copied: string[] = [];

beforeEach(() => {
  vi.useFakeTimers();
  copied.length = 0;
  Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
  document.execCommand = execCommand;
});
afterEach(() => vi.useRealTimers());

const word = () => screen.getByRole("button").textContent;
const click = async () => {
  fireEvent.click(screen.getByRole("button"));
  await act(() => vi.advanceTimersByTimeAsync(0));
};

test("copies the text and says so once it is copied, for a while", async () => {
  let arrive = () => {};
  writeText.mockReturnValue(
    new Promise((resolve) => {
      arrive = resolve;
    }),
  );
  render(<CopyBox text="codex mcp add stet" />);
  await click();
  expect(writeText).toHaveBeenCalledExactlyOnceWith("codex mcp add stet");
  expect(word()).toBe("Copy");
  await act(async () => arrive());
  expect(word()).toBe("Copied");
  await act(() => vi.advanceTimersByTimeAsync(2000));
  expect(word()).toBe("Copy");
});

test("without a clipboard the text is selected and copied, or left selected for the author", async () => {
  writeText.mockRejectedValue(new Error("refused"));
  execCommand.mockImplementation(() => {
    copied.push(String(getSelection()));
    return copied.length > 1;
  });
  render(<CopyBox text="the text" />);
  await click();
  expect(word()).toBe("Press Ctrl C");
  expect(String(getSelection())).toBe("the text");
  await click();
  expect(word()).toBe("Copied");
  expect(copied).toEqual(["the text", "the text"]);
});

test("another text has not been copied yet", async () => {
  writeText.mockResolvedValue();
  const { rerender } = render(<CopyBox text="one" />);
  await click();
  expect(word()).toBe("Copied");
  rerender(<CopyBox text="two" />);
  expect(word()).toBe("Copy");
});
