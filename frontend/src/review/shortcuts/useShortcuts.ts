import { useEffect, useEffectEvent } from "react";
import { isComposing } from "../../shared/composing";
import type { Issue, Verdict } from "../../shared/types";
import { isCovered } from "../../ui/Overlay";
import { DECISIONS, sendable } from "../state/model";

interface ShortcutActions {
  undo: () => void;
  /** Close the open issue, or the search if none is open. */
  leave: () => void;
  /** Open the search and select what it looks for. */
  find: () => void;
  zoom: (step: 1 | -1 | 0) => void;
  step: (by: 1 | -1) => void;
  write: (n: number) => void;
  send: (n: number, verdict: Verdict) => void;
  /** A reply or a box is on its way: a key pressed now is not meant for the issue that is open until then. */
  busy: () => boolean;
}

/** The keyboard shortcuts of the review page. `issue`: the open one, which takes the verdicts. */
export function useShortcuts({
  issue,
  writing,
  actions,
}: {
  issue: Issue | null;
  writing: boolean;
  actions: ShortcutActions;
}): void {
  const press = useEffectEvent((event: KeyboardEvent) => {
    if (isComposing(event)) return;
    const { key } = event;
    const active = document.activeElement as HTMLElement;
    const typing = ["TEXTAREA", "INPUT", "SELECT"].includes(active.tagName);
    if (key === "Escape" && typing) return active.blur();
    if (typing || isCovered()) return;
    if ((event.metaKey || event.ctrlKey) && !event.shiftKey && key === "z") {
      event.preventDefault();
      return actions.undo();
    }
    if (event.metaKey || event.ctrlKey || event.altKey) return;
    if (key === "Escape") return actions.leave();
    if (key === "/") {
      event.preventDefault();
      return actions.find();
    }
    const zoom = ({ "+": 1, "=": 1, "-": -1, "0": 0 } as const)[key];
    if (zoom !== undefined) return actions.zoom(zoom);
    if (key === "j" || key === "k") return actions.step(key === "j" ? 1 : -1);
    const decision = DECISIONS.find(({ shortcut }) => shortcut === key);
    if (!issue || !(decision || /^[c1-4]$/.test(key))) return;
    event.preventDefault();
    if (!event.repeat && !actions.busy()) answer(issue, key, decision);
  });

  /** Do what the button for the key does. */
  const answer = (issue: Issue, key: string, decision?: (typeof DECISIONS)[number]) => {
    const { picks, verdicts } = sendable(issue, writing);
    const send = (verdict: Verdict) => actions.send(issue.n, verdict);
    if (/\d/.test(key)) {
      const pick = picks[Number(key) - 1];
      if (pick !== undefined) send({ decision: "pick", pick });
    } else if (decision && verdicts.includes(decision.key)) send({ decision: decision.key });
    else if (!decision || decision.needsText) actions.write(issue.n); // a change or a question has to be written first
  };

  useEffect(() => {
    document.addEventListener("keydown", press);
    return () => document.removeEventListener("keydown", press);
  }, []);
}
