import { render } from "@testing-library/react";
import { expect, test } from "vitest";
import { DiffLines } from "./DiffLines";

/** Each line as its kind and its text, with the part that differs in [brackets]. */
function drawn(diff: string): string[] {
  const lines = render(<DiffLines diff={diff} />).container.querySelectorAll("pre > div");
  return [...lines].map((line) => {
    const part = line.querySelector("mark");
    if (part) part.textContent = `[${part.textContent}]`;
    return `${line.className}: ${line.textContent}`;
  });
}

test("a line replaced by one line shows the part that differs", () => {
  expect(drawn("@@ -1 +1 @@\n-the old text\n+the new text")).toEqual([
    "hunk: @@ -1 +1 @@",
    "del: -the [old] text",
    "add: +the [new] text",
  ]);
});

test("a line that only gained or lost words keeps the rest of it", () => {
  expect(drawn("-a b d\n+a b c d")).toEqual(["del: -a b d", "add: +a b [c ]d"]);
});

test("lines that were replaced by more or fewer lines show no parts", () => {
  expect(drawn("-one\n-two\n+one and two")).toEqual(["del: -one", "del: -two", "add: +one and two"]);
});

test("a changed line may begin with dashes or pluses; only the names of a file are its head", () => {
  const file = (name: string) => [`--- ${name}@v1`, `+++ ${name}@v2`, "@@ -1,2 +1,2 @@"];
  const changed = [" same", "--- a dash", "+++ a plus"];
  const kinds = drawn([...file("a.tex"), ...changed, ...file("b.tex"), ...changed].join("\n"));
  const wanted = ["hunk", "hunk", "hunk", "", "del", "add"];
  expect(kinds.map((line) => line.split(":")[0])).toEqual([...wanted, ...wanted]);
  expect(drawn("--- a dash\n+++ a plus").map((line) => line.split(":")[0])).toEqual(["del", "add"]);
});
