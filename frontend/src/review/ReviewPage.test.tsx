import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import type { BuiltView } from "../shared/types";
import { ASK, entry, fakeService, issue, view } from "./fake-service";
import ReviewPage from "./ReviewPage";
import { card, cards, field, key, open, opened, pass, pick, press, write } from "./test-page";

test("lists what waits for the author, and other issues by filter", async () => {
  await open(view([issue(1), issue(2, { turn: "closed" }), issue(3)]));
  expect(cards()).toEqual([1, 3]);
  expect(document.title).toBe("Paper · Stet");
  fireEvent.click(screen.getByRole("button", { name: /^1\s*Confirmed$/ }));
  expect(cards()).toEqual([2]);
  expect(localStorage.getItem("stet-filter")).toBe("closed");
});

test("the keyboard goes through the issues, confirms and takes back", async () => {
  const service = await open(view([issue(1), issue(2)]));
  await key("j");
  expect(opened().dataset.n).toBe("1");
  await key("y");
  expect(service.sent("post")).toMatchObject([{ n: 1, text: "", decision: "ok" }]);
  expect(cards()).toEqual([2]);
  expect(opened().dataset.n).toBe("2");
  expect(screen.getByRole("status").textContent).toContain("#1: Confirmed");
  await key("z", { metaKey: true });
  expect(service.sent("retract")).toEqual([{ n: 1 }]);
  expect(opened().dataset.n).toBe("1");
});

test("a change has to be written before it can be sent", async () => {
  const service = await open(view([issue(1)]));
  await key("j");
  expect(within(opened()).queryByRole("button", { name: "Change" })).toBeNull();
  await key("x");
  expect(document.activeElement).toBe(field());
  write("shorter");
  await press("Change");
  expect(service.sent("post")).toMatchObject([{ n: 1, text: "shorter", decision: "fix" }]);
});

test("a digit picks an option, and what is written goes with it", async () => {
  const service = await open(view([issue(1, { ask: ASK }), issue(2)]));
  await key("j");
  expect(within(opened()).queryByRole("button", { name: "Confirm" })).toBeNull();
  write("and the next line");
  await key("Escape");
  await key("2");
  expect(service.sent("post")).toMatchObject([{ n: 1, text: "and the next line", decision: "pick", pick: "Keep" }]);
});

test("letters and digits stand for the buttons that are there; the others open the reply box, or nothing", async () => {
  const service = await open(view([issue(1, { ask: ASK }), issue(2, { turn: "agent" })]));
  fireEvent.click(screen.getByRole("button", { name: /^2\s*All$/ }));
  await key("j");
  for (const name of ["y", "4"]) await key(name); // an open question is not confirmed, and it has two answers
  await key("j");
  for (const name of ["y", "h", "1"]) await key(name); // it waits for the assistant
  expect(service.sent("post")).toEqual([]);
  expect(opened().querySelector("textarea")).toBeNull();
  await key("c");
  expect(document.activeElement).toBe(field());
});

test("an issue under the pointer shows itself on both sides", async () => {
  await open(view([issue(1), issue(2)]));
  const hot = () => [...document.querySelectorAll<HTMLElement>("[data-hot]")].map(({ dataset }) => dataset.n);
  const [first, second] = document.querySelectorAll("article");
  fireEvent.pointerOver(second.querySelector("h2")!);
  expect(new Set(hot())).toEqual(new Set(["2"]));
  expect(hot().length).toBeGreaterThan(1);
  fireEvent.pointerOver(first);
  expect(new Set(hot())).toEqual(new Set(["1"]));
  fireEvent.pointerOver(first.parentElement!);
  expect(hot()).toEqual([]);
});

test("an answer that arrives while the author types shows at once and leaves the reply box alone", async () => {
  const service = await open(view([issue(1), issue(2), issue(3)]));
  await key("j");
  const box = field();
  const others = document.querySelector('article[data-n="3"]')!;
  write("half a sentence");
  box.setSelectionRange(4, 4);
  service.answer(1, "A new answer");
  service.change(2, { title: "Another title" });
  await pass(4000);
  expect(opened().textContent).toContain("A new answer");
  expect(document.querySelector('article[data-n="2"]')!.textContent).toContain("Another title");
  expect(document.querySelector('article[data-n="3"]')).toBe(others);
  expect(field()).toBe(box);
  expect([box.value, box.selectionStart, document.activeElement]).toEqual(["half a sentence", 4, box]);
});

test("the reply box stays when the issue being written in is closed or gets options meanwhile", async () => {
  const service = await open(view([issue(1)]));
  await key("j");
  const box = field();
  write("wait");
  service.answer(1, "Which one?", { ask: ASK });
  await pass(4000);
  expect(within(opened()).getByRole("button", { name: /Delete/ })).toBeTruthy();
  fireEvent.change(box, { target: { value: "" } });
  service.change(1, { turn: "closed", ask: null });
  await pass(4000);
  expect(field()).toBe(box);
});

test("a draft is stored shortly after the last key, and at once on leaving the box", async () => {
  const service = await open(view([issue(1)]));
  await key("j");
  write("a");
  await pass(300);
  write("ab");
  await pass(300);
  expect(service.sent("draft")).toEqual([]);
  await pass(300);
  expect(service.sent("draft")).toEqual([{ n: 1, text: "ab" }]);
  expect(screen.getByText("Draft saved")).toBeTruthy();
  write("abc");
  fireEvent.blur(field());
  expect(service.sent("draft").at(-1)).toEqual({ n: 1, text: "abc" });
});

test("a reply that could not be sent keeps its text and says why", async () => {
  const service = await open(view([issue(1)]));
  await key("j");
  write("shorter");
  await pass(600);
  service.refuse = "no room";
  await press("Change");
  expect(field().value).toBe("shorter");
  expect(opened().textContent).toContain("no room");
  await press("Change");
  expect(service.sent("post")).toHaveLength(1);
});

test("an issue the assistant works on opens its reply box on demand", async () => {
  await open(view([issue(1, { turn: "agent" })]));
  fireEvent.click(screen.getByRole("button", { name: /^1\s*In progress$/ }));
  await key("j");
  expect(opened().querySelector("textarea")).toBeNull();
  await key("c");
  expect(document.activeElement).toBe(field());
});

test("a long reply that was superseded is folded until asked for", async () => {
  const long = "word ".repeat(40);
  await open(
    view([
      issue(1, {
        entries: [
          entry({ text: long }),
          entry({ actor: "user", text: "no", decision: "fix" }),
          entry({ text: long, version: 2 }),
        ],
      }),
    ]),
  );
  await key("j");
  expect(document.querySelectorAll(".entry.short")).toHaveLength(1);
  await press("Show all");
  expect(document.querySelectorAll(".entry.short")).toHaveLength(0);
});

test("says that the service is gone and recovers by itself", async () => {
  const service = await open(view([issue(1)]));
  service.down = true;
  await pass(3100);
  expect(screen.getByRole("alert").textContent).toContain("The review service cannot be reached");
  service.down = false;
  await pass(3100);
  expect(screen.queryByRole("alert")).toBeNull();
});

test("a failed build is reported with its details, and the pages stay", async () => {
  const service = await open(view([issue(1)]));
  service.stale = true;
  await pass(3100);
  service.refuse = "main.tex:3: Undefined control sequence";
  fireEvent.click(screen.getByRole("button", { name: "Update pages" }));
  await pass(1);
  expect(screen.getByRole("alert").textContent).toContain("Undefined control sequence");
  expect(cards()).toEqual([1]);
});

test("a search narrows the list and the counts, and Enter opens the first match", async () => {
  await open(
    view([
      issue(1),
      issue(2, { title: "The upper bound" }),
      issue(3, { entries: [entry({ text: "The **Bound** is loose" })] }),
      issue(4, { turn: "closed", title: "Bound" }),
    ]),
  );
  await key("/");
  const search = screen.getByRole("searchbox");
  expect(document.activeElement).toBe(search);
  fireEvent.change(search, { target: { value: "bound the" } });
  expect(cards()).toEqual([2, 3]);
  expect(screen.getByRole("button", { name: /^2\s*To review$/ })).toBeTruthy();
  fireEvent.change(search, { target: { value: "loose" } });
  await key("Enter");
  expect(opened().dataset.n).toBe("3");
  fireEvent.change(search, { target: { value: "nothing like it" } });
  expect(cards()).toEqual([3]);
  await key("Escape");
  expect(cards()).toEqual([]);
  await key("Escape");
  expect(screen.queryByRole("searchbox")).toBeNull();
  expect(cards()).toEqual([1, 2, 3]);
});

test("says when a search finds nothing", async () => {
  await open(view([issue(1)]));
  await key("/");
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "xyz" } });
  expect(document.querySelector("aside")!.textContent).toContain("No issue here contains “xyz”");
});

test("a reply that comes in below the view is announced in the open issue, and only there", async () => {
  const service = await open(view([issue(1), issue(2)]));
  await key("j");
  expect(screen.queryByRole("button", { name: "New reply" })).toBeNull();
  service.answer(2, "Elsewhere");
  await pass(4000);
  expect(screen.queryByRole("button", { name: "New reply" })).toBeNull();
  service.answer(1, "Here");
  await pass(4000);
  expect(within(opened()).getByRole("button", { name: "New reply" })).toBeTruthy();
});

test("replies show their lists and code, titles and first words read as plain text", async () => {
  await open(
    view([issue(1, { title: "Use `\\revised`", entries: [entry({ text: "Done:\n- the `bound`\n- <b>raw</b>" })] })]),
  );
  expect(document.querySelector('article[data-n="1"]')!.textContent).toContain("Done: the bound <b>raw</b>");
  await key("j");
  expect([...opened().querySelectorAll(".rich li")].map((item) => item.textContent)).toEqual([
    "the bound",
    "<b>raw</b>",
  ]);
  expect(opened().querySelector("h2 code")!.textContent).toBe("\\revised");
});

test("a reply that is being read is not folded when the next one comes in", async () => {
  const service = await open(view([issue(1, { entries: [entry({ text: "word ".repeat(40) })] })]));
  await key("j");
  service.answer(1, "One more thing");
  await pass(4000);
  expect(document.querySelectorAll(".entry.short")).toHaveLength(0);
  await key("Escape");
  await key("j");
  expect(document.querySelectorAll(".entry.short")).toHaveLength(1);
});

test("one reply at a time: keys held down or pressed while a reply is on its way do nothing", async () => {
  const service = await open(view([issue(1), issue(2), issue(3)]));
  await key("j");
  service.wait = 500;
  await key("y", { repeat: true });
  expect(service.sent("post")).toEqual([]);
  await key("y");
  await key("y");
  await key("h");
  await pass(600);
  expect(service.sent("post")).toMatchObject([{ n: 1, text: "", decision: "ok" }]);
  expect(opened().dataset.n).toBe("2");
});

test("Ctrl+Enter sends the verdict that stands out", async () => {
  const service = await open(view([issue(1), issue(2, { ask: ASK })]));
  await key("j");
  write("shorter");
  await key("Enter", { ctrlKey: true });
  expect(service.sent("post")).toMatchObject([{ n: 1, text: "shorter", decision: "fix" }]);
  field().focus();
  await key("Enter", { ctrlKey: true });
  expect(service.sent("post")).toHaveLength(1); // an open question has no verdict that stands out
});

test("after a comment on a drawn box no other issue opens, and the next step goes on from there", async () => {
  const mine = issue(2, { kind: "comment", opened_by: "user", entries: [], draft: "Unclear" });
  const service = await open(view([issue(1), mine, issue(3)]));
  await key("j");
  await key("j");
  await press("Change");
  expect(service.sent("post")).toHaveLength(1);
  expect(opened()).toBeNull();
  await key("j");
  expect(opened().dataset.n).toBe("3");
});

test("a comment with text in it is deleted only when the author is sure", async () => {
  const service = await open(view([issue(1, { kind: "comment", opened_by: "user", entries: [], draft: "Unclear" })]));
  await key("j");
  const sure = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
  await press("Delete this comment");
  expect(service.sent("withdraw")).toEqual([]);
  await press("Delete this comment");
  expect(service.sent("withdraw")).toEqual([{ n: 1 }]);
  sure.mockRestore();
});

test("leaving hands over the draft, and coming back opens the same issue", async () => {
  const service = await open(view([issue(1), issue(2)]));
  await key("j");
  await key("j");
  write("half");
  fireEvent(window, new Event("pagehide"));
  expect(service.sent("draft")).toEqual([{ n: 2, text: "half" }]);
  document.body.innerHTML = "";
  render(<ReviewPage slug="paper" />);
  await pass(1);
  expect(opened().dataset.n).toBe("2");
});

test("a draft that could not be stored says so and is stored once the service is back", async () => {
  const service = await open(view([issue(1)]));
  await key("j");
  service.down = true;
  write("half");
  await pass(3100);
  expect(opened().textContent).toContain("Draft not saved yet");
  expect(within(opened()).getByRole<HTMLButtonElement>("button", { name: "Change" }).disabled).toBe(true);
  service.down = false;
  await pass(3100);
  expect(service.sent("draft")).toEqual([{ n: 1, text: "half" }]);
  expect(opened().textContent).toContain("Draft saved");
});

test("says when there is no document at the address", async () => {
  const service = fakeService(view([]));
  service.missing = true;
  render(<ReviewPage slug="nope" />);
  await pass(1);
  expect(screen.getByRole("alert").textContent).toContain("no document at this address");
});

test("the list of the assistant's issues says how to set it to work", async () => {
  await open(view([issue(1, { turn: "agent" })]));
  fireEvent.click(screen.getByRole("button", { name: /^1\s*In progress$/ }));
  expect(document.querySelector("aside")!.textContent).toContain("work through the replies in the inbox of paper");
});

test("a draft that could not be stored survives a new view and is stored later", async () => {
  const service = await open(view([issue(1), issue(2)]));
  await key("j");
  service.refuse = "disk full";
  write("keep me");
  await pass(600);
  field().blur();
  service.answer(2, "More.");
  await pass(3100);
  expect(field().value).toBe("keep me");
  expect(service.sent("draft").at(-1)).toEqual({ n: 1, text: "keep me" });
});

test("undo waits its turn: a second one while the first is on its way does nothing", async () => {
  const service = await open(view([issue(1), issue(2)]));
  await key("j");
  await key("y");
  await key("y");
  service.wait = 50;
  const undo = () => fireEvent.click(screen.getByRole("button", { name: "Undo" }));
  undo();
  undo();
  await pass(200);
  expect(service.sent("retract")).toEqual([{ n: 2 }]);
});

test("a comment that could not be deleted stays, with the reason", async () => {
  const service = await open(view([issue(1, { opened_by: "user", kind: "comment", entries: [] })]));
  await key("j");
  service.refuse = "busy";
  await press("Delete this comment");
  expect(screen.getByRole("alert").textContent).toContain("The comment was not deleted.");
  expect(cards()).toEqual([1]);
});

test("a sent reply is not called unsent when the issues cannot be read again, and cannot be sent twice", async () => {
  const service = await open(view([issue(1), issue(2)]));
  await key("j");
  write("shorter");
  await pass(600);
  service.broken = "view";
  await press("Change");
  expect(service.sent("post")).toHaveLength(1);
  expect(opened().textContent).not.toContain("Not sent");
  expect(opened().textContent).not.toContain("Draft saved");
  expect(field().value).toBe("");
  expect(screen.getByRole("status").textContent).toContain("#1: reply sent");
  expect(screen.getByRole("alert").textContent).toContain("The review service cannot be reached");
  for (let polls = 0; polls < 2; polls++) {
    await pass(3100);
    expect(screen.getByRole("alert").textContent).toContain("The review service cannot be reached");
    act(() => (document.activeElement as HTMLElement).blur());
    await key("y");
  }
  expect(service.sent("post")).toHaveLength(1);
  service.broken = "";
  await pass(3100);
  expect(screen.queryByRole("alert")).toBeNull();
  expect(opened().dataset.n).toBe("1");
  expect(opened().dataset.turn).toBe("agent");
  expect(within(opened()).getByText("shorter")).toBeTruthy();
});

test("a box, a deletion and taking back count as done when only reading the issues again fails", async () => {
  const service = await open(view([issue(1), issue(2, { kind: "comment", opened_by: "user", entries: [] })]));
  await key("j");
  await key("y");
  service.broken = "view";
  await key("z", { metaKey: true });
  expect(screen.getByRole("status").textContent).toContain("#1: reply taken back");
  service.broken = "";
  await pass(3100);
  expect(opened().dataset.n).toBe("1");
  await key("j");
  service.broken = "view";
  await press("Delete this comment");
  expect(screen.getByRole("status").textContent).toContain("#2: deleted");
  service.broken = "";
  await pass(3100);
  expect(cards()).toEqual([1]);
});

test("differences that cannot be loaded are reported, and can be asked for again", async () => {
  const service = await open(
    view([issue(1, { entries: [entry({ version: 1 }), entry({ version: 2 })] })], { version: 2 }),
  );
  await key("j");
  service.broken = "diff";
  await press("Changes");
  expect(screen.getByRole("alert").textContent).toContain("The changes could not be loaded");
  expect(document.querySelector("dialog[open]")).toBeNull();
  service.broken = "";
  await press("Changes");
  expect(document.querySelector("dialog[open]")!.textContent).toContain("new text");
});

const news = () => [...document.querySelectorAll<HTMLElement>("[data-news]")];

test("a reply that comes in is shown in the list, on the page and beside its status until the issue is opened", async () => {
  const badges = [{ p: 1, x: 0.1, y: 0.1 }];
  const service = await open(view([issue(1), issue(2, { turn: "agent", page: 1, badges })]));
  expect(news()).toEqual([]);
  service.answer(2, "Shorter now.");
  await pass(3100);
  const status = screen.getByRole("button", { name: /^2\s*To review$/ });
  expect(card(2).textContent).toContain("New reply");
  expect(news()).toHaveLength(4); // the number on the page, the card, and the counts of its status and of all
  expect(status.querySelector("[data-news]")).toBeTruthy();
  expect(card(1).dataset.news).toBeUndefined();
  await pick(2);
  expect(news()).toEqual([]);
  await pick(2);
  expect(card(2).textContent).not.toContain("New reply");
});

test("a reply that comes into the open issue is marked there, and is not news once the issue is closed", async () => {
  const service = await open(view([issue(1), issue(2, { turn: "agent" })]));
  fireEvent.click(screen.getByRole("button", { name: /^2\s*All$/ }));
  await pick(2);
  service.answer(2, "Done.");
  await pass(3100);
  expect(within(opened()).getByText(/^New · /)).toBeTruthy();
  await key("Escape");
  expect(opened()).toBeNull();
  expect(news()).toEqual([]);
});

test("the replies of a document that is built while the page is open are not news", async () => {
  const built = view([issue(1), issue(2)]);
  const service = await open({ ...built, built: false, issues: [] } as unknown as BuiltView);
  service.view = { ...built, events: 5, built_at: "2026-01-02T11:00:00+08:00" };
  await pass(3100);
  expect(cards()).toEqual([1, 2]);
  expect(news()).toEqual([]);
  service.answer(2, "Shorter now.");
  await pass(3100);
  expect(card(2).dataset.news).toBeDefined();
});
