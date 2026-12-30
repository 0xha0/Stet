import { memo, useCallback, useImperativeHandle, useRef } from "react";
import { cx } from "../../shared/cx";
import { dots, t } from "../../shared/i18n";
import type { Issue } from "../../shared/types";
import { Icon } from "../../ui/Icon";
import { Inline, plain } from "../../ui/RichText";
import { Badge } from "../common/Badge";
import { type ReplyState, unsent } from "../state/model";
import styles from "./IssueCard.module.css";
import { type OpenActions, type OpenHandle, OpenIssue } from "./OpenIssue";

export interface CardActions extends OpenActions {
  /** Open an issue, or none; `movePage`: and show its place on the pages. */
  focus: (n: number | null, movePage?: boolean) => void;
}

/** The elements of a card that the list measures and moves. */
export interface CardHandle {
  readonly n: number;
  readonly element: HTMLElement;
  readonly head: HTMLElement;
  /** what an open card shows; null while it is closed */
  readonly open: OpenHandle | null;
  select(): void;
}

/** One issue in the list. `named`: whether its status has to be said, because the filter does not name it already.
 * `hot`: whether the pointer is over it, here or on a page. `news`: whether it has a reply the author has not opened.
 * `reply`: what the reply box needs to know, for the open
 * one; null for the others. `register`: takes the handle of the card while it is there. */
export const IssueCard = memo(function IssueCard({
  issue,
  version,
  named,
  hot,
  news,
  reply,
  actions,
  register,
}: {
  issue: Issue;
  version: number;
  named: boolean;
  hot: boolean;
  news: boolean;
  reply: ReplyState | null;
  actions: CardActions;
  register: (n: number, card: CardHandle | null) => void;
}) {
  const { n, turn } = issue;
  const open = reply !== null;
  const status = dots(news && t("reply.arrived"), statusOf(issue, named));
  const facts = open ? whereabouts(issue) : gist(issue);
  const card = useRef<HTMLElement>(null);
  const head = useRef<HTMLDivElement>(null);
  const title = useRef<HTMLButtonElement>(null);
  const inside = useRef<OpenHandle>(null);
  useImperativeHandle(
    useCallback((handle: CardHandle | null) => register(n, handle), [register, n]),
    () => ({
      n,
      get element() {
        return card.current!;
      },
      get head() {
        return head.current!;
      },
      get open() {
        return inside.current;
      },
      select: () => title.current!.focus({ preventScroll: true }),
    }),
    [n],
  );
  return (
    <article
      ref={card}
      data-n={n}
      data-turn={turn}
      data-hot={hot || undefined}
      data-news={news || undefined}
      className={cx(styles.card, open && styles.open)}
    >
      {/* biome-ignore lint/a11y/noStaticElementInteractions: the button in it is for the keyboard */}
      {/* biome-ignore lint/a11y/useKeyWithClickEvents: the button in it is for the keyboard */}
      <div className={styles.head} ref={head} onClick={() => actions.focus(open ? null : n, true)}>
        <header>
          <div className={styles.number}>
            <Badge n={n} turn={turn} />
          </div>
          <h2 className={styles.title}>
            <button ref={title} type="button" aria-expanded={open}>
              <Inline text={issue.title || t("issue.untitled")} />
            </button>
          </h2>
          <span className={styles.way}>
            <Icon name="down" />
          </span>
        </header>
        {/* biome-ignore lint/a11y/noStaticElementInteractions: a click here is for selecting text */}
        {/* biome-ignore lint/a11y/useKeyWithClickEvents: a click here is for selecting text */}
        <div className={styles.facts} onClick={open ? (event) => event.stopPropagation() : undefined}>
          {status ? <span className={styles.status}>{status}</span> : null}
          {status && facts ? " · " : null}
          {facts}
        </div>
      </div>
      {reply ? <OpenIssue issue={issue} version={version} reply={reply} actions={actions} ref={inside} /> : null}
    </article>
  );
});

/** What sets an issue apart, or its status if that is to be `named`. */
function standing(issue: Issue, named: boolean): string {
  if (unsent(issue)) return t("status.unsent");
  if (issue.changed) return t("status.changed");
  if (issue.ask) return t("status.choose");
  return named ? t(`status.${issue.turn}`) : "";
}

const statusOf = (issue: Issue, named: boolean) =>
  dots(
    standing(issue, named),
    issue.turn === "closed" && issue.rounds > 1 && t("status.rounds", { n: issue.rounds }),
    issue.draft && t("status.draft"),
  );

function whereabouts(issue: Issue): string {
  return dots(
    t(`issue.${issue.kind}`),
    issue.source,
    issue.file && `${issue.file}:${issue.line}`,
    issue.page ? t("page.n", { n: issue.page }) : t("issue.unplaced"),
    issue.lost && !issue.changed && t("issue.lost"),
  );
}

/** What was said last, unless the title says it already; else where the issue comes from. */
function gist(issue: Issue): string {
  const last = issue.entries.findLast((entry) => entry.text || entry.pick);
  if (last) {
    const said = dots(last.pick?.label, last.text);
    if (last.decision && !issue.ask) return t("said", { label: t(`verdict.${last.decision}`), text: plain(said) });
    const words = plain(issue.ask ? issue.ask.question : said);
    if (!words.startsWith(plain(issue.title.replace(/…$/, "")))) return words;
  }
  return dots(issue.source, issue.page > 0 && t("page.n", { n: issue.page }));
}
