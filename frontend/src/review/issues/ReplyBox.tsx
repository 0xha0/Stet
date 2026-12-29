import { type KeyboardEvent, type RefObject, useEffect } from "react";
import { isComposing } from "../../shared/composing";
import { cx } from "../../shared/cx";
import { t } from "../../shared/i18n";
import type { Issue, Verdict } from "../../shared/types";
import { Button } from "../../ui/Button";
import { TextArea } from "../../ui/Field";
import { type ReplyState, sendable, takesReply, unsent } from "../state/model";
import { Options } from "./Options";
import styles from "./ReplyBox.module.css";
import { Verdicts } from "./Verdicts";

export interface ReplyActions {
  /** Open the reply box of an issue that does not wait for the author. */
  write: (n: number) => void;
  /** The cursor is in the reply box: it stays open whatever becomes of the issue. */
  enter: (n: number) => void;
  type: (n: number, text: string) => void;
  /** Store what was typed now. */
  store: () => void;
  send: (n: number, verdict: Verdict) => void;
  /** Delete a comment that was never sent. */
  remove: (n: number) => void;
}

/** What the author can do next, which depends on where the issue stands: one that waits for the assistant or is closed
 * shows a button that opens the box, the others show the box at once, below the options the assistant offers, if any.
 * An option is sent by the click on it, with whatever is written in the box. */
export function ReplyBox({
  issue,
  writing,
  saved,
  offline,
  busy,
  sending,
  refused,
  actions,
  field,
}: ReplyState & { issue: Issue; actions: ReplyActions; field: RefObject<HTMLTextAreaElement | null> }) {
  useEffect(() => {
    // the box took no input while the reply was on its way
    if (refused && document.activeElement === document.body) field.current?.focus();
  }, [refused, field]);
  const { n, ask, draft } = issue;
  const closed = issue.turn === "closed";
  const own = unsent(issue);
  const { verdicts, lead } = sendable(issue, writing);

  if (!takesReply(issue, writing)) {
    return (
      <div className={cx(styles.reply, styles.closed)}>
        <span>{closed ? "" : t("reply.waiting")}</span>
        <Button finger onClick={() => actions.write(n)}>
          {t(closed ? "reply.reopen" : "reply.more")}
        </Button>
      </div>
    );
  }

  const hint = closed || own ? "reply.write" : "reply.optional";
  const send = (verdict: Verdict) => actions.send(n, verdict);
  const press = (event: KeyboardEvent) => {
    if (event.key !== "Enter" || !(event.metaKey || event.ctrlKey) || isComposing(event.nativeEvent)) return;
    if (lead) send({ decision: lead });
  };
  const remove = () => {
    if (!draft.trim() || confirm(t("reply.delete.sure"))) actions.remove(n);
  };
  return (
    <div className={cx(styles.reply, !writing && !draft && styles.small)} inert={busy}>
      {ask ? (
        <div className={styles.options}>
          <Options
            ask={ask}
            sending={sending?.pick}
            disabled={offline}
            onPick={(pick) => send({ decision: "pick", pick })}
          />
        </div>
      ) : null}
      <div className={styles.text}>
        <TextArea
          ref={field}
          value={draft}
          aria-label={t("reply.label", { n })}
          placeholder={t(ask ? "reply.instead" : hint)}
          onChange={(event) => actions.type(n, event.target.value)}
          onFocus={() => actions.enter(n)}
          onBlur={actions.store}
          onKeyDown={press}
        />
      </div>
      <div className={styles.refused} aria-live="polite">
        {refused && t("reply.failed", { error: refused })}
      </div>
      <div className={styles.verdicts}>
        <Verdicts
          verdicts={verdicts}
          lead={lead}
          sending={sending?.decision}
          disabled={offline}
          onGive={(decision) => send({ decision })}
        />
      </div>
      {saved !== null || own ? (
        <div className={styles.foot}>
          <span>{saved === null ? "" : t(saved ? "reply.saved" : "reply.unsaved")}</span>
          {own ? (
            <Button look="quiet" onClick={remove}>
              {t("reply.delete")}
            </Button>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
