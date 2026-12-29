import { memo, type Ref, useImperativeHandle, useRef } from "react";
import type { Issue } from "../../shared/types";
import { answers, type ReplyState } from "../state/model";
import { NewReply } from "./NewReply";
import styles from "./OpenIssue.module.css";
import { type ReplyActions, ReplyBox } from "./ReplyBox";
import { Source } from "./Source";
import { Thread, type ThreadActions, type ThreadHandle } from "./Thread";

export type OpenActions = ThreadActions & ReplyActions;

/** Its elements for the card. */
export interface OpenHandle extends Omit<ThreadHandle, "latest"> {
  readonly element: HTMLElement;
  readonly field: HTMLTextAreaElement | null;
}

/** What an open issue shows below its title: the source, the replies, and what the author can do next. */
export const OpenIssue = memo(function OpenIssue({
  issue,
  version,
  reply,
  actions,
  ref,
}: {
  issue: Issue;
  version: number;
  reply: ReplyState;
  actions: OpenActions;
  ref?: Ref<OpenHandle>;
}) {
  const inside = useRef<HTMLDivElement>(null);
  const thread = useRef<ThreadHandle>(null);
  const box = useRef<HTMLDivElement>(null);
  const field = useRef<HTMLTextAreaElement>(null);
  useImperativeHandle(
    ref,
    () => ({
      get element() {
        return inside.current!;
      },
      get field() {
        return field.current;
      },
      get news() {
        return thread.current!.news;
      },
      get replies() {
        return thread.current!.replies;
      },
    }),
    [],
  );
  return (
    <div className={styles.open} ref={inside}>
      <div className={styles.above}>
        <div className={styles.source}>
          <Source before={issue.before} after={issue.after} />
        </div>
        <Thread issue={issue} version={version} actions={actions} ref={thread} />
      </div>
      <div className={styles.reply} ref={box}>
        <div className={styles.sign}>
          <NewReply
            seq={issue.entries.findLast(answers)?.seq ?? 0}
            place={() => thread.current!.latest}
            covered={() => box.current!.offsetHeight}
          />
        </div>
        <ReplyBox issue={issue} {...reply} actions={actions} field={field} />
      </div>
    </div>
  );
});
