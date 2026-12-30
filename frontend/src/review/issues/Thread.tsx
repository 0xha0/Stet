import { Fragment, type Ref, useImperativeHandle, useRef, useState } from "react";
import type { DiffQuery } from "../../shared/api";
import { t } from "../../shared/i18n";
import type { Issue } from "../../shared/types";
import type { FileRange } from "../diff/DiffDialog";
import { answers } from "../state/model";
import { Changed } from "./Changed";
import { Entry } from "./Entry";
import { Note } from "./Note";
import styles from "./Thread.module.css";

export interface ThreadActions {
  /** Take back the author's latest reply to an issue. */
  undo: (n: number) => void;
  /** An earlier reply was opened, and stays so for this visit. */
  unfold: (seq: number) => void;
  isUnfolded: (seq: number) => boolean;
  showDiff: (range: FileRange) => void;
  loadDiff: (query: DiffQuery) => Promise<string>;
}

export interface ThreadHandle {
  readonly replies: HTMLElement[];
  /** the latest reply of the assistant */
  readonly latest: HTMLElement | null;
  /** what is new: how a confirmed text changed, else the latest reply */
  readonly news: HTMLElement | null;
}

/** The replies of an issue. A long one that a later reply of the assistant has superseded is folded, unless the author
 * has opened it. */
export function Thread({
  issue,
  version,
  actions,
  ref,
}: {
  issue: Issue;
  version: number;
  actions: ThreadActions;
  ref?: Ref<ThreadHandle>;
}) {
  const node = useRef<HTMLDivElement>(null);
  useImperativeHandle(ref, () => {
    const one = (what: string) => node.current!.querySelector<HTMLElement>(what);
    return {
      get replies() {
        return [...node.current!.querySelectorAll<HTMLElement>("[data-reply]")];
      },
      get latest() {
        return one("[data-reply=latest]");
      },
      get news() {
        return one("[data-changed]") ?? one("[data-reply=latest]");
      },
    };
  }, []);
  const { entries, file } = issue;
  const [known] = useState(() => entries.at(-1)?.seq ?? 0); // what comes later arrives under the author's eyes
  const latest = entries.findLastIndex(answers);
  // the open question stands above the reply box
  const open = issue.ask ? entries.findLastIndex((entry) => entry.ask) : -1;
  return (
    <div className={styles.thread} ref={node}>
      {entries.map((entry, i) => {
        const before = entries[i - 1]?.version;
        const since = before && entry.version > before ? before : 0;
        return (
          <Fragment key={entry.seq}>
            {entry.reopens ? (
              <div className={styles.place} data-reply="">
                <Note icon="back">{t("event.reopens")}</Note>
              </div>
            ) : null}
            <div className={styles.place} data-reply={i === latest ? "latest" : ""}>
              <Entry
                entry={entry}
                since={since}
                news={answers(entry) && entry.seq > known}
                question={i !== open}
                folded={i < latest && !actions.isUnfolded(entry.seq)}
                onRetract={entry.actor === "user" && i === entries.length - 1 ? () => actions.undo(issue.n) : undefined}
                onDiff={() => actions.showDiff({ from: since, to: entry.version, file })}
                onUnfold={() => actions.unfold(entry.seq)}
              />
            </div>
          </Fragment>
        );
      })}
      {issue.changed ? (
        <div className={styles.place} data-changed="">
          <Changed
            issue={issue}
            version={version}
            loadDiff={actions.loadDiff}
            onDiff={(from) => actions.showDiff({ from, to: version, file })}
          />
        </div>
      ) : null}
    </div>
  );
}
