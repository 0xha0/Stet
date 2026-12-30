import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { type Message, t } from "../shared/i18n";
import type { DocumentEntry, Overview } from "../shared/types";
import Home from "./Home";

const EMPTY: Overview = { documents: [], agent_seen: null, root: "" };
const PAPER: DocumentEntry = {
  project: "my paper",
  title: "A paper",
  source: "/docs/paper",
  user: 3,
  agent: 0,
  hold: 0,
  closed: 2,
  built_at: "2026-12-29T10:57:57+08:00",
  version: 4,
  pdf_sha: "abc",
  page_w: 612,
  page_h: 792,
  cover: "p-1.png",
};
const NEW: DocumentEntry = {
  project: "new",
  source: "/docs/new",
  user: 0,
  agent: 0,
  hold: 0,
  closed: 0,
  built_at: null,
};
const BROKEN: DocumentEntry = { project: "broken", error: "no spans.json" };

const fetchMock = vi.fn<typeof fetch>();
const answer = (overview: Overview) => fetchMock.mockImplementation(async () => Response.json(overview));
const pass = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));
const open = async (overview: Overview) => {
  answer(overview);
  render(<Home />);
  await pass(0);
};
const title = (key: Message) => screen.queryByRole("heading", { level: 2, name: t(key) });
const step = (key: Message) => screen.getByRole("heading", { level: 3, name: t(key) }).closest("li")!;
const connect = () => step("home.connect");
const hand = () => step("home.hand");
const again = () => within(connect()).queryByRole("button", { name: t("home.connect.again") });
const folder = () => screen.getByRole<HTMLInputElement>("textbox", { name: t("home.hand.folder") });
const failure = () => screen.queryByRole("alert");
const how = () => within(connect()).getByText(t("home.connect.how"));
const shown = (node: HTMLElement) => !node.closest("[hidden]");
const setHidden = (hidden: boolean) => {
  vi.spyOn(document, "hidden", "get").mockReturnValue(hidden);
  return act(async () => {
    document.dispatchEvent(new Event("visibilitychange"));
  });
};

beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => {
  vi.useRealTimers();
});

test("an empty service shows the three steps and waits for the assistant", async () => {
  await open(EMPTY);
  expect(document.title).toBe(t("home.title"));
  expect(title("home.docs")).toBeNull();
  expect(title("home.start")).not.toBeNull();
  expect(screen.getAllByRole("heading", { level: 3 })).toHaveLength(3);
  expect(connect().firstElementChild!.textContent).toBe("1");
  expect(shown(how())).toBe(true);
  expect(screen.getByRole("status").textContent).toBe(t("home.connect.waiting"));
  expect(again()).toBeNull();
  expect(connect().querySelector("pre")!.textContent).toContain(`${location.origin}/mcp`);
  expect(hand().querySelector("pre")!.textContent).toContain(t("prompt.document.folder"));
  expect(folder().placeholder).toBe("/Users/you/my-paper");
  expect(hand().querySelector("p:last-child")!.textContent).toBe("");
});

test("documents are listed with their cover, counts and version", async () => {
  await open({ ...EMPTY, documents: [PAPER, NEW, BROKEN] });
  const [paper, fresh, broken] = screen.getAllByRole("link");
  expect(paper.getAttribute("href")).toBe("/p/my%20paper/");
  expect(paper.querySelector("img")!.getAttribute("src")).toBe("/p/my%20paper/pages/p-1.png?v=abc");
  expect(
    [...paper.querySelectorAll<HTMLElement>("[data-turn]")].map((span) => [span.dataset.turn, span.textContent]),
  ).toEqual([
    ["user", `${t("status.user")} 3`],
    ["closed", `${t("status.closed")} 2`],
  ]);
  expect(paper.textContent).toContain(t("version.built", { n: 4, when: "12-29 10:57" }));
  expect(paper.querySelector("bdi")!.textContent).toBe("/docs/paper");
  expect(within(fresh).getByText("new")).toBeTruthy();
  expect(fresh.querySelector("img")).toBeNull();
  expect(within(fresh).getByText(t("home.doc.empty"))).toBeTruthy();
  expect(within(fresh).getByText(t("home.doc.unbuilt"))).toBeTruthy();
  expect(within(broken).getByText(t("home.doc.error", { error: "no spans.json" }))).toBeTruthy();
  expect(within(broken).queryByText(t("home.doc.unbuilt"))).toBeNull();
  expect(title("home.more")).not.toBeNull();
  expect(screen.queryByRole("heading", { level: 3, name: t("home.read") })).toBeNull();
});

test("documents alone do not say that an assistant is connected", async () => {
  await open({ ...EMPTY, documents: [PAPER] });
  expect(screen.getByRole("status").textContent).toBe(t("home.connect.waiting"));
  expect(shown(how())).toBe(true);
  expect(hand().textContent).toContain(t("home.hand.first"));
});

test("once it is connected, the instructions open on request", async () => {
  await open({ ...EMPTY, agent_seen: "2026-12-29T11:00:00+08:00" });
  expect(hand().textContent).not.toContain(t("home.hand.first"));
  expect(shown(how())).toBe(false);
  fireEvent.click(again()!);
  expect(shown(how())).toBe(true);
  fireEvent.click(again()!);
  expect(shown(how())).toBe(false);
});

test("a failure is shown and goes away; the documents stay", async () => {
  await open({ ...EMPTY, documents: [PAPER] });
  const card = screen.getByRole("link");
  expect(failure()).toBeNull();
  fetchMock.mockRejectedValue(new TypeError("Failed to fetch"));
  await pass(3000);
  expect(failure()!.textContent).toBe(t("home.failed"));
  expect(screen.getByRole("link")).toBe(card);
  answer({ ...EMPTY, documents: [PAPER] });
  await pass(3000);
  expect(failure()).toBeNull();
  expect(screen.getByRole("link")).toBe(card);
});

test("a service that never answered shows only the failure", async () => {
  fetchMock.mockImplementation(async () => Response.json({ error: "broken" }, { status: 500 }));
  render(<Home />);
  await pass(0);
  expect(failure()).not.toBeNull();
  expect(screen.queryAllByRole("heading", { level: 2 })).toEqual([]);
});

test("the check mark is drawn only when the assistant connects while the page is open", async () => {
  await open(EMPTY);
  const sign = () => connect().firstElementChild!.firstElementChild?.getAttribute("class");
  expect(sign()).toBeUndefined();
  answer({ ...EMPTY, agent_seen: "2026-12-29T11:00:00+08:00" });
  await pass(3000);
  expect(sign()).toContain("slow");
  expect(screen.getByRole("status").textContent).toBe(t("home.connect.seen", { when: "12-29 11:00" }));
  expect(again()).not.toBeNull();
  answer({ ...EMPTY, agent_seen: "2026-12-29T11:05:00+08:00" });
  await pass(3000);
  expect(sign()).not.toContain("slow");
});

test("a page opened after the assistant connected draws nothing", async () => {
  await open({ ...EMPTY, agent_seen: "2026-12-29T11:00:00+08:00" });
  expect(connect().querySelector("svg")!.getAttribute("class")).not.toContain("slow");
});

test("on Windows a folder is written as there, also when it was copied in quotes", async () => {
  vi.spyOn(navigator, "userAgent", "get").mockReturnValue("Mozilla/5.0 (Windows NT 10.0; Win64; x64)");
  await open(EMPTY);
  expect(folder().placeholder).toBe("C:\\Users\\you\\my-paper");
  fireEvent.change(folder(), { target: { value: '"D:\\my papers\\one\\"' } });
  expect(hand().querySelector("pre")!.textContent).toBe(
    t("prompt.document", { folder: "D:\\my papers\\one", url: `${location.origin}/mcp` }),
  );
  vi.restoreAllMocks();
});

test("a folder outside of the root is pointed out", async () => {
  await open({ ...EMPTY, root: "/docs" });
  const hint = hand().querySelector("p:last-child")!;
  expect(folder().placeholder).toBe("/docs/my-paper");
  expect(hint.textContent).toBe(t("home.hand.under", { root: "/docs" }));
  for (const [path, outside] of [
    ["/elsewhere/a", true],
    ["/docs2/a", true],
    ["/docs/a/", false],
    ["/docs/", false],
    ["a", false],
  ] as const) {
    fireEvent.change(folder(), { target: { value: path } });
    expect(hint.textContent, path).toBe(t(outside ? "home.hand.outside" : "home.hand.under", { root: "/docs" }));
  }
  fireEvent.change(folder(), { target: { value: " /docs/a/ " } });
  expect(hand().querySelector("pre")!.textContent).toBe(
    t("prompt.document", { folder: "/docs/a", url: `${location.origin}/mcp` }),
  );
});

test("what is typed survives new data", async () => {
  await open(EMPTY);
  const input = folder();
  input.focus();
  fireEvent.change(input, { target: { value: "/docs/pap" } });
  input.setSelectionRange(3, 3);
  answer({ ...EMPTY, documents: [PAPER], agent_seen: "2026-12-29T11:00:00+08:00" });
  await pass(3000);
  expect(screen.getByRole("link")).toBeTruthy();
  expect(folder()).toBe(input);
  expect(document.activeElement).toBe(input);
  expect([input.value, input.selectionStart]).toEqual(["/docs/pap", 3]);
  expect(hand().querySelector("pre")!.textContent).toContain("/docs/pap");
});

test("the choice of client changes the command", async () => {
  await open(EMPTY);
  const command = () => connect().querySelector("details pre")!.textContent;
  expect(command()).toContain("claude mcp add");
  const codex = screen.getByRole("button", { name: "Codex", hidden: true });
  fireEvent.click(codex);
  expect(command()).toBe(`codex mcp add stet --url ${location.origin}/mcp`);
  expect(codex.getAttribute("aria-pressed")).toBe("true");
});

test("a hidden page asks for nothing and asks at once when it is visible again", async () => {
  await open(EMPTY);
  await setHidden(true);
  await pass(9000);
  expect(fetchMock).toHaveBeenCalledTimes(1);
  await setHidden(false);
  expect(fetchMock).toHaveBeenCalledTimes(2);
});
