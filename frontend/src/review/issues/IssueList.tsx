import { type Ref, useCallback, useImperativeHandle, useLayoutEffect, useRef } from "react";
import type { LooseMark } from "../../shared/types";
import { hovering } from "../common/hover";
import type { Browsed, Filter, ReplyState } from "../state/model";
import type { ListScreen } from "../state/screen";
import { Empty, Waiting } from "./Empty";
import { type CardActions, type CardHandle, IssueCard } from "./IssueCard";
import styles from "./IssueList.module.css";
import { keepPlace, type ListParts, listScreen } from "./place";
import { Tip } from "./Tip";
import { Unfiled } from "./Unfiled";

export interface ListActions extends CardActions {
  openUnfiled: (open: boolean) => void;
  /** The pointer is over an issue, or over none. */
  hover: (n: number | null) => void;
  /** Show a loose mark on its page. */
  showMark: (mark: LooseMark) => void;
  /** The author knows that a box can be drawn. */
  knowDrawing: () => void;
}

export interface ListProps {
  project: string;
  /** the version the pages show; null before the first build */
  version: number | null;
  browsed: Browsed;
  filter: Filter;
  /** the assistant comes for the replies by itself */
  comes: boolean;
  query: string | null;
  focus: number | null;
  /** the issue under the pointer */
  hot: number | null;
  /** what the reply box of the open issue needs to know */
  reply: ReplyState;
  loose: LooseMark[];
  looseOpen: boolean;
  looseShown: string | null;
  /** the author knows that a box can be drawn */
  drawn: boolean;
  actions: ListActions;
  ref?: Ref<ListScreen>;
}

/** The issues the filter and the search leave, and what stands around them. */
export function IssueList({
  project,
  version,
  browsed,
  filter,
  comes,
  query,
  focus,
  hot,
  reply,
  loose,
  looseOpen,
  looseShown,
  drawn,
  actions,
  ref,
}: ListProps) {
  const list = useRef<HTMLDivElement>(null);
  const ghosts = useRef<HTMLDivElement>(null);
  const mark = useRef<HTMLButtonElement>(null);
  const screen = useRef<ListScreen>(null);
  const handles = useRef(new Map<number, CardHandle>());
  const order = useRef(browsed.listed);
  const register = useCallback((n: number, card: CardHandle | null) => {
    if (card) handles.current.set(n, card);
    else handles.current.delete(n);
  }, []);
  const { listed, found, counts, news } = browsed;
  const words = query?.trim() ?? "";
  const built = version !== null;

  useLayoutEffect(() => {
    order.current = listed;
  }, [listed]);
  useLayoutEffect(() => {
    const card = (n: number | null) => (n === null ? undefined : handles.current.get(n));
    const parts: ListParts = {
      list: list.current!,
      ghosts: ghosts.current!,
      mark: () => mark.current,
      card,
      cards: () => order.current.flatMap(({ n }) => card(n) ?? []),
    };
    const made = listScreen(parts);
    screen.current = made;
    return keepPlace(parts, (n) => made.reveal(n, true));
  }, []);
  useImperativeHandle(ref, () => screen.current!, []);

  const hover = hovering(
    (target) => [...handles.current.values()].find(({ element }) => element.contains(target))?.n ?? null,
    actions.hover,
  );
  return (
    <div className={styles.list} ref={list} {...hover}>
      <div className={styles.tip}>{built && !drawn ? <Tip onKnown={actions.knowDrawing} /> : null}</div>
      {found.length && filter === "agent" && !query && !comes ? (
        <Waiting project={project} n={listed.length} what="review.waiting" />
      ) : null}
      {listed.map((issue) => (
        <IssueCard
          key={issue.n}
          issue={issue}
          version={version ?? 0}
          named={filter !== issue.turn}
          hot={issue.n === hot}
          news={news.has(issue.n)}
          reply={issue.n === focus ? reply : null}
          actions={actions}
          register={register}
        />
      ))}
      {built && found.length ? null : (
        <Empty project={project} built={built} filter={filter} query={words} waiting={counts.agent} comes={comes} />
      )}
      {loose.length ? (
        <div className={styles.unfiled}>
          <Unfiled
            marks={loose}
            open={looseOpen}
            shown={looseShown}
            onOpen={actions.openUnfiled}
            onPick={actions.showMark}
            ref={mark}
          />
        </div>
      ) : null}
      <div ref={ghosts} />
    </div>
  );
}
