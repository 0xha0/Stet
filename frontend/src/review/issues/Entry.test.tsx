import { render } from "@testing-library/react";
import { expect, test } from "vitest";
import type { Entry as Said } from "../../shared/types";
import { ASK, entry } from "../fake-service";
import { Entry } from "./Entry";

function drawn(over: Partial<Said>): string {
  const none = () => {};
  const said = entry({ actor: "user", ts: "", text: "", ...over });
  const { container } = render(
    <Entry entry={said} since={0} news={false} folded={false} question onDiff={none} onUnfold={none} />,
  );
  return container.textContent!;
}

test("each verdict shows its own word, with or without a text", () => {
  expect(drawn({ decision: "fix", text: "shorter" })).toBe("Author: Changeshorter");
  expect(drawn({ decision: "talk", text: "why?" })).toBe("Author: Discusswhy?");
  expect(drawn({ decision: "ok", text: "fine" })).toBe("Author: Confirmfine");
  expect(drawn({ decision: "hold", text: "later" })).toBe("Author: Holdlater");
  expect(drawn({ decision: null, text: "a comment" })).toBe("Author: Commenta comment");
  expect(drawn({ decision: "ok" })).toBe("Confirmed");
  expect(drawn({ decision: "hold" })).toBe("On hold");
});

test("the option that was chosen is shown, with what was written beside it", () => {
  const pick = ASK.options[1];
  expect(drawn({ decision: "pick", pick })).toBe("Author: ChosenKeep");
  expect(drawn({ decision: "pick", pick, text: "but shorter" })).toBe("Author: ChosenKeepbut shorter");
});

test("a reply of the assistant says for which version it was written, and what it asked", () => {
  expect(drawn({ actor: "agent", version: 2, text: "Done.", ask: ASK })).toBe("Assistant: Version 2Done.Keep it?");
  expect(drawn({ actor: "agent", version: 0, text: "Hello" })).toBe("Assistant: ReplyHello");
});
