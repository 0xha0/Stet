// The one place that talks to the service.
import type { Handover, Meta, Overview, Rect, Verdict, View } from "./types";

/** The service answered that it will not do what it was asked. */
export class Refused extends Error {
  constructor(
    readonly status: number,
    reason: string,
  ) {
    super(reason);
  }
}

/** No answer came from the service. */
export class Unreachable extends Error {}

async function request<T>(url: string, body?: object, keepalive = false): Promise<T> {
  const response = await fetch(
    url,
    body && { method: "POST", keepalive, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) },
  ).catch((error: Error) => {
    throw new Unreachable(error.message, { cause: error });
  });
  const data = await response.json();
  if (!response.ok) throw new Refused(response.status, data.error || response.statusText);
  return data as T;
}

export const overview = () => request<Overview>("/api/home");
export const chooseLanguage = (language: string) => request<{ language: string }>("/api/language", { language });

export interface DiffQuery {
  a: number;
  b: number;
  file?: string;
  issue?: number;
}

/** The build that the author looks at while they reply: its version, and how the issue reads in it. */
export interface Seen {
  version: number;
  rev: string;
}

export const projectUrl = (slug: string) => `/p/${encodeURIComponent(slug)}/`;

/** The operations on one document. */
export function projectApi(slug: string) {
  const base = projectUrl(slug);
  return {
    view: () => request<View>(`${base}view`),
    meta: () => request<Meta>(`${base}meta`),
    diff: async (query: DiffQuery) => {
      const asked = new URLSearchParams();
      for (const [name, value] of Object.entries(query)) asked.set(name, String(value));
      const { diff } = await request<{ diff: string }>(`${base}diff?${asked}`);
      return diff;
    },
    build: () => request<unknown>(`${base}build`, {}),
    post: (n: number, text: string, verdict: Verdict, seen?: Seen) =>
      request<unknown>(`${base}post`, { n, text, ...verdict, ...seen }),
    /** `leaving`: the page closes and does not wait for the answer. */
    draft: (n: number, text: string, leaving = false) => request<unknown>(`${base}draft`, { n, text }, leaving),
    /** `pdf`: the hash of the PDF whose pages the box was drawn on. */
    note: ({ p, ...box }: Rect, pdf: string) =>
      request<{ n: number }>(`${base}note`, { page: p, ...box, pdf }).then(({ n }) => n),
    retract: (n: number) => request<unknown>(`${base}retract`, { n }),
    withdraw: (n: number) => request<unknown>(`${base}withdraw`, { n }),
    live: (on: boolean) => request<Handover>(`${base}live`, { on }),
    handOver: () => request<Handover>(`${base}handover`, {}),
  };
}
export type ProjectApi = ReturnType<typeof projectApi>;
export const pageUrl = (slug: string, name: string, pdfSha: string) => `${projectUrl(slug)}pages/${name}?v=${pdfSha}`;
/** The same page in a sharper resolution. */
export const sharperUrl = (page: string, dpi: number) => `${page}&dpi=${dpi}`;
