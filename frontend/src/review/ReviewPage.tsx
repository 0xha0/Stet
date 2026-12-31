import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { t } from "../shared/i18n";
import { recall, remember } from "../shared/prefs";
import type { LooseMark } from "../shared/types";
import { DiffDialog, type DiffDialogHandle, type FileRange } from "./diff/DiffDialog";
import { Header } from "./header/Header";
import { Problem } from "./header/Problem";
import { IssuePanel } from "./issues/IssuePanel";
import styles from "./ReviewPage.module.css";
import { Split } from "./Split";
import { KeyList } from "./shortcuts/KeyList";
import { useShortcuts } from "./shortcuts/useShortcuts";
import { createReview } from "./state/review";
import { VIEWERS } from "./viewers";

const NONE: LooseMark[] = [];

/** The page of one document: places its areas and hands each its share of the state. */
export default function ReviewPage({ slug }: { slug: string }) {
  const [review] = useState(() => createReview(slug));
  const state = useSyncExternalStore(review.subscribe, review.snapshot);
  const [original, setOriginal] = useState(() => Boolean(recall("original")));
  const diff = useRef<DiffDialogHandle>(null);
  const [actions] = useState(() => ({
    ...review.actions,
    showDiff: (range: FileRange) => {
      diff.current?.show(range);
    },
  }));
  const { view, focus, hot, filter, trouble, problem } = state;
  const { reply } = review;
  const built = view?.built ? view : null;
  const Viewer = built && VIEWERS[built.viewer];

  useEffect(() => review.watch(), [review]);
  const title = view?.title;
  useEffect(() => {
    if (title !== undefined) document.title = t("review.title", { title });
  }, [title]);
  useShortcuts({ issue: review.issue(focus) ?? null, writing: reply.writing, actions });

  const colour = (original: boolean) => {
    remember("original", original ? 1 : "");
    setOriginal(original);
  };
  return (
    <>
      <div className={styles.page}>
        <Header
          document={view}
          stale={state.stale}
          building={state.building}
          original={original}
          onOriginal={colour}
          actions={actions}
        />
        {trouble !== null ? <Problem text={trouble} /> : null}
        {trouble === null && problem ? <Problem {...problem} onClose={actions.dismiss} /> : null}
        <main className={styles.main}>
          <section className={styles.pages}>
            {built && Viewer ? (
              <Viewer
                slug={slug}
                view={built}
                focus={focus}
                hot={hot}
                news={review.browsed.news}
                filter={filter}
                original={original}
                onHover={actions.hover}
                onPick={actions.focus}
                onPickMark={actions.pickMark}
                onBox={actions.note}
                ref={review.screens.viewer}
              />
            ) : null}
          </section>
          <Split />
          <aside className={styles.issues}>
            <IssuePanel
              project={slug}
              version={built?.version ?? null}
              browsed={view && review.browsed}
              filter={filter}
              query={state.query}
              focus={focus}
              hot={hot}
              reply={reply}
              loose={view?.unassigned ?? NONE}
              looseOpen={state.unfiledOpen}
              looseShown={state.mark}
              notice={state.toast}
              handing={review.handing}
              drawn={state.drawn}
              help={<KeyList />}
              actions={actions}
              list={review.screens.list}
              searchField={review.screens.search}
            />
          </aside>
        </main>
      </div>
      <DiffDialog load={actions.loadDiff} onFail={actions.diffFailed} ref={diff} />
    </>
  );
}
