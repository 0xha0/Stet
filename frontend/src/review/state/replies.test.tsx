// What the author does to the issues goes to the service once, and leaves the author where they are.
import { fireEvent } from "@testing-library/react";
import { expect, test } from "vitest";
import { issue, view } from "../fake-service";
import { button, cards, field, key, open, opened, pass, pick, press, problem, toast, write } from "../test-page";

const comment = (n: number) => issue(n, { kind: "comment", opened_by: "user", entries: [] });

test("a reply that arrives does not take the author from the issue they opened meanwhile", async () => {
  const service = await open(view([issue(1), issue(2), issue(3)]));
  await key("j");
  service.wait = 500;
  await key("y");
  await pick(3);
  field().focus();
  await pass(600);
  expect(service.sent("post")).toMatchObject([{ n: 1, text: "", decision: "ok" }]);
  expect(opened().dataset.n).toBe("3");
  expect(document.activeElement).toBe(field());
  expect(field().closest(".small")).toBeNull();
  expect(cards()).toEqual([2, 3]);
});

test("a deletion does not close the issue opened meanwhile", async () => {
  const service = await open(view([comment(1), issue(2)]));
  await key("j");
  service.wait = 500;
  await press("Delete this comment");
  await pick(2);
  await pass(600);
  expect(cards()).toEqual([2]);
  expect(opened().dataset.n).toBe("2");
});

test("a reply or a deletion asked for twice is done once", async () => {
  const service = await open(view([issue(1), comment(2)]));
  await key("j");
  service.wait = 500;
  const confirm = button("Confirm");
  confirm.click();
  confirm.click();
  await pass(600);
  expect(service.sent("post")).toHaveLength(1);
  await press("Delete this comment");
  await press("Delete this comment");
  await pass(600);
  expect(service.sent("withdraw")).toHaveLength(1);
  expect(problem()).toBe("");
});

test("no key sends a reply while the service cannot be reached", async () => {
  const service = await open(view([issue(1), issue(2)]));
  await key("j");
  write("shorter");
  service.down = true;
  await pass(3100);
  expect(problem()).toContain("The review service cannot be reached");
  service.down = false; // the page learns it when it asks again
  fireEvent.keyDown(field(), { key: "Enter", ctrlKey: true });
  field().blur();
  await key("y");
  expect(service.sent("post")).toEqual([]);
  await pass(3100);
  await key("y");
  expect(service.sent("post")).toMatchObject([{ n: 1, text: "shorter", decision: "ok" }]);
});

test("a reply that was not taken back says what the service said, and can be taken back later", async () => {
  const service = await open(view([issue(1), issue(2)]));
  await key("j");
  await key("y");
  service.refuse = "the log is locked";
  await key("z", { metaKey: true });
  expect(problem()).toContain("the log is locked");
  expect(toast()).not.toContain("something followed");
  await key("z", { metaKey: true });
  expect(service.sent("retract")).toEqual([{ n: 1 }]);
  expect(toast()).toContain("#1: reply taken back");
});

test("a reply that the assistant has answered meanwhile is not taken back, for that reason", async () => {
  const service = await open(view([issue(1), issue(2)]));
  await key("j");
  write("shorter");
  await press("Change");
  service.answer(1, "Done.");
  service.refuse = "the latest entry is not a reply of the author";
  await key("z", { metaKey: true });
  expect(toast()).toContain("#1: not taken back: something followed this reply.");
  expect(problem()).toBe("");
});

test("a reply that cannot be taken back any more does not keep the ones before it from being taken back", async () => {
  const service = await open(view([issue(1), issue(2)]));
  await key("j");
  await key("y");
  write("shorter");
  await press("Change");
  service.answer(2, "Done.");
  service.refuse = "the latest entry is not a reply of the author";
  await key("z", { metaKey: true });
  expect(toast()).toContain("#2: not taken back");
  await key("z", { metaKey: true });
  expect(service.sent("retract")).toEqual([{ n: 1 }]);
  expect(toast()).toContain("#1: reply taken back");
});

test("without the service nothing is taken back, and the page says that it is gone", async () => {
  const service = await open(view([issue(1), issue(2)]));
  await key("j");
  await key("y");
  service.down = true;
  await key("z", { metaKey: true });
  expect(problem()).toContain("The review service cannot be reached");
  service.down = false;
  await pass(3100);
  expect(problem()).toBe("");
  await key("z", { metaKey: true });
  expect(service.sent("retract")).toEqual([{ n: 1 }]);
});

test("a verdict and a box are about the build on the screen, though a newer one is there", async () => {
  const service = await open(view([issue(1, { rev: "old words" })], { version: 3, pdf_sha: "f00" }));
  const rebuilt = { ...service.view, version: 4, pdf_sha: "bar", issues: [issue(1, { rev: "new words" })] };
  await pick(1);
  service.view = rebuilt;
  await press("Confirm");
  expect(service.sent("post")).toMatchObject([{ n: 1, version: 3, rev: "old words" }]);

  service.view = { ...service.view, version: 5, pdf_sha: "baz" };
  const mouse = { pointerId: 1, pointerType: "mouse", isPrimary: true };
  const page = document.querySelector<HTMLElement>('[data-p="1"]')!;
  page.getBoundingClientRect = () => new DOMRect(0, 0, 100, 100);
  fireEvent.pointerDown(page, { ...mouse, clientX: 10, clientY: 10 });
  fireEvent.pointerMove(window, { ...mouse, clientX: 60, clientY: 60 });
  fireEvent.pointerUp(window, mouse);
  await pass(1);
  expect(service.sent("note")).toMatchObject([{ page: 1, x: 0.1, pdf: "bar" }]);
});
