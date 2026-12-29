import { fireEvent } from "@testing-library/react";
import { expect, test } from "vitest";
import { issue, view } from "../fake-service";
import { card, open, opened, pass, pick } from "../test-page";

test("a click on the head of a card opens it, and the next one closes it", async () => {
  await open(view([issue(1), issue(2)]));
  await pick(2);
  expect(opened()).toBe(card(2));
  await pick(2);
  expect(opened()).toBeNull();
});

test("a click on the facts of an open card is for selecting them", async () => {
  await open(view([issue(1)]));
  await pick(1);
  fireEvent.click(document.querySelector("article .facts")!);
  await pass(1);
  expect(opened()).toBe(card(1));
});
