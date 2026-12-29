// The page's requests and the fake service agree with the real one: contract.json is made by scripts/make_contract.py,
// which sends the same requests to the real service.
import { expect, test } from "vitest";
import { projectApi } from "../shared/api";
import type { Entry, Issue } from "../shared/types";
import contract from "./contract.json";
import { fakeService, issue, view } from "./fake-service";

interface Case {
  before: Partial<Issue>;
  requests: { call: [name: string, ...args: unknown[]]; path: string; body: object }[];
  after: Partial<Issue>;
}

/** What contract.json tells of an issue; the service numbers and dates entries in its own way. */
function told(found: Issue, keys: string[]) {
  const plain = (said: Entry | null) => said && { ...said, seq: 0, ts: "" };
  const all = { ...found, verdict: plain(found.verdict), entries: found.entries.map(plain) };
  return Object.fromEntries(Object.entries(all).filter(([key]) => keys.includes(key)));
}

test.each(Object.entries(contract as unknown as Record<string, Case>))("%s", async (_, { before, requests, after }) => {
  const service = fakeService(view([issue(1, before)]));
  const api = projectApi("doc") as unknown as Record<string, (...args: unknown[]) => Promise<unknown>>;
  for (const {
    call: [name, ...args],
  } of requests)
    await api[name](...args);
  expect(service.posts).toEqual(requests.map(({ path, body }) => ({ path, body })));
  const keys = Object.keys(after);
  expect(told(service.view.issues[0], keys)).toEqual(told(after as Issue, keys));
});
