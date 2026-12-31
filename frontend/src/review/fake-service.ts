// A review service in memory, for the tests: answers what the page asks and remembers what it was sent.
// contract.test.ts holds it to what the real service did with the same requests.
import { vi } from "vitest";
import type { Seen } from "../shared/api";
import type { Ask, BuiltView, Entry, Handover, Issue, Turn, Verdict } from "../shared/types";

let seq = 0;
export const entry = (over: Partial<Entry> = {}): Entry => ({
  seq: ++seq,
  ts: "2026-01-02T10:00:00+08:00",
  actor: "agent",
  text: "A reply.",
  decision: null,
  version: 1,
  round: 1,
  rev: "",
  reopens: false,
  ...over,
});

export const issue = (n: number, over: Partial<Issue> = {}): Issue => ({
  n,
  kind: "change",
  title: `Title ${n}`,
  source: "R1",
  opened_by: "agent",
  box: null,
  entries: [entry({ text: `Why ${n}` })],
  decision: null,
  verdict: null,
  ask: null,
  turn: "user",
  changed: false,
  rounds: 1,
  file: "main.tex",
  line: n,
  lines: [["main.tex", n, n]],
  page: 1,
  rects: [{ p: 1, x: 0.1, y: n / 100, w: 0.2, h: 0.01, k: "added", lo: 0.1, hi: 0.9 }],
  badges: [{ p: 1, x: 0.05, y: n / 100 }],
  before: "old",
  after: "new",
  rev: "",
  lost: false,
  draft: "",
  ...over,
});

export const ASK: Ask = {
  question: "Keep it?",
  options: [
    { label: "Delete", detail: "shorter", recommended: true, closes: false },
    { label: "Keep", detail: "", recommended: false, closes: true },
  ],
};

export const view = (issues: Issue[], over: Partial<BuiltView> = {}): BuiltView => ({
  title: "Paper",
  built: true,
  built_at: "2026-01-02T09:00:00+08:00",
  events: 1,
  viewer: "pages",
  version: 1,
  pdf_sha: "abc",
  page_w: 612,
  page_h: 792,
  dpi: [150, 300, 450],
  photos: [],
  pages: ["p-1.png"],
  unassigned: [],
  issues,
  ...over,
});

const DIFF = "--- a\n+++ b\n@@ -1 +1 @@\n-old text\n+new text";

/** Whose move it is after the author replied. */
function turnAfter(said: Entry): Turn {
  if (said.decision === "hold") return "hold";
  const accepts = said.decision === "ok" || said.pick?.closes;
  return accepts && !said.text ? "closed" : "agent";
}

type Sent = { n: number; text: string; on?: boolean } & Verdict & Seen;

/** An issue after the author's reply. */
function replied(found: Issue, { text, decision, pick, version, rev }: Sent): Issue {
  const said = entry({ actor: "user", text, decision, version, rev, round: found.rounds });
  const option = found.ask?.options.find(({ label }) => label === pick);
  if (option) said.pick = option;
  return {
    ...found,
    turn: turnAfter(said),
    ask: decision === "hold" ? found.ask : null,
    draft: "",
    decision,
    verdict: said,
    entries: [...found.entries, said],
  };
}

export function fakeService(first: BuiltView) {
  const before = new Map<number, Issue>(); // each issue as it was before the author's last reply
  const service = {
    view: first,
    stale: false,
    live: false,
    listening: false,
    handedOver: 0, // the last event that was handed over
    down: false,
    broken: "", // the one path that cannot be reached
    missing: false,
    wait: 0, // how long a change takes to be answered, in ms
    refuse: "", // the reason the next change is refused with
    unreadable: "", // the reason the document is refused with
    posts: [] as { path: string; body: Record<string, unknown> }[],
    diffs: [] as Record<string, string>[], // the versions, files and issues that differences were asked of
    /** Change one issue as the service would, so that the next poll finds it. */
    change(n: number, over: Partial<Issue>) {
      const issues = service.view.issues.map((i) => (i.n === n ? { ...i, ...over } : i));
      service.view = { ...service.view, events: service.view.events + 1, issues };
    },
    answer(n: number, text: string, over: Partial<Issue> = {}) {
      const found = service.view.issues.find((i) => i.n === n)!;
      service.change(n, { turn: "user", entries: [...found.entries, entry({ text })], ...over });
    },
    sent: (path: string) => service.posts.filter((post) => post.path === path).map(({ body }) => body),
  };

  const handover = (): Handover => {
    const { live, listening, handedOver } = service;
    const replies = service.view.issues.filter(({ turn }) => turn === "agent");
    const coming = replies.filter(({ entries }) => live || entries.at(-1)!.seq <= handedOver).length;
    return { live, listening, unsent: replies.length - coming, coming, working: 0 };
  };

  const change = (path: string, body: Sent): unknown => {
    service.posts.push({ path, body: { ...body } });
    const { issues, events } = service.view;
    const found = issues.find((i) => i.n === body.n)!;
    switch (path) {
      case "live":
        service.live = Boolean(body.on);
        return handover();
      case "handover":
        service.handedOver = seq;
        return handover();
      case "draft":
        service.view = { ...service.view, issues: issues.map((i) => (i === found ? { ...i, draft: body.text } : i)) };
        break;
      case "post":
        before.set(found.n, found);
        service.change(found.n, replied(found, body));
        break;
      case "retract":
        service.change(found.n, {
          ...before.get(found.n),
          draft: [found.entries.at(-1)!.text, found.draft].filter(Boolean).join("\n\n"),
        });
        break;
      case "withdraw":
        service.view = { ...service.view, events: events + 1, issues: issues.filter((i) => i !== found) };
        break;
      case "note": {
        const n = Math.max(0, ...issues.map((i) => i.n)) + 1;
        const noted = issue(n, { kind: "comment", opened_by: "user", entries: [] });
        service.view = { ...service.view, events: events + 1, issues: [...issues, noted] };
        return { n };
      }
    }
    return {};
  };

  const read = (path: string): unknown => {
    if (path === "view") return service.view;
    if (path === "diff") return { diff: DIFF };
    const { built_at, events } = service.view;
    return { built_at, events, stale: service.stale, handover: handover() };
  };

  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    const [address, query] = url.split("?");
    const path = address.replace(/^\/p\/[^/]+\//, "");
    if (path === "diff") service.diffs.push(Object.fromEntries(new URLSearchParams(query)));
    if (service.down || path === service.broken) throw new TypeError("fetch failed");
    if (service.missing) return Response.json({ error: "no review project" }, { status: 404 });
    if (service.unreadable && init?.method !== "POST")
      return Response.json({ error: service.unreadable }, { status: 400 });
    if (init?.method !== "POST") return Response.json(read(path));
    if (service.wait) await new Promise((done) => setTimeout(done, service.wait));
    if (service.refuse) {
      const error = service.refuse;
      service.refuse = "";
      return Response.json({ error }, { status: 400 });
    }
    return Response.json(change(path, JSON.parse(String(init.body))));
  });
  return service;
}
