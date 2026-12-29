// What the service answers, and the few types that only the pages need.
import type { Decision, Turn } from "./shapes";

export type * from "./shapes";

/** The states of an issue, in the order the pages list them. */
export const TURNS = ["user", "agent", "hold", "closed"] as const satisfies readonly Turn[];

/** What the author decides about an issue: `pick` names the option they chose. */
export interface Verdict {
  decision: Decision;
  pick?: string;
}
