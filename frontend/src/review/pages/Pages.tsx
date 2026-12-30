import { useEffect, useImperativeHandle, useLayoutEffect, useMemo, useRef, useState } from "react";
import { pageUrl } from "../../shared/api";
import { recall, remember } from "../../shared/prefs";
import { kept } from "../../shared/same";
import { hovering } from "../common/hover";
import type { ViewerProps } from "../viewer";
import { enableDrawing } from "./drawing";
import { marksByPage, type PageMarks } from "./marks";
import { stamp, stroke } from "./motion";
import { Page } from "./Page";
import styles from "./Pages.module.css";
import { type Size, Viewport } from "./viewport";
import { ZoomBar } from "./ZoomBar";
import { readZoom, realWidth } from "./zoom";

export function Pages({
  slug,
  view,
  focus,
  hot,
  news,
  filter,
  original,
  onHover,
  onPick,
  onPickMark,
  onBox,
  ref,
}: ViewerProps) {
  const desk = useRef<HTMLDivElement>(null);
  const viewport = useRef<Viewport>(null);
  const arm = useRef<(on: boolean) => void>(() => {});
  const { pages, issues, unassigned, photos, pdf_sha, page_w, page_h, dpi } = view;
  const real = realWidth(page_w);
  const known = useRef<PageMarks[]>([]); // pages whose marks stay the same are not drawn again
  const marks = useMemo(
    () => marksByPage({ pages, issues, unassigned }, news).map((page, i) => kept(known.current[i], page)),
    [pages, issues, unassigned, news],
  );
  useLayoutEffect(() => {
    known.current = marks;
  }, [marks]);
  const [size, setSize] = useState<Size>({ zoom: null, width: 0 });
  const [settled, setSettled] = useState<number>();
  const [armed, setArmed] = useState(false);

  // biome-ignore lint/correctness/useExhaustiveDependencies: made once; the next effect tells it a new real size
  useLayoutEffect(() => {
    const onSize = (next: Size) => {
      remember("zoom", next.zoom ?? "");
      setSize(next);
    };
    const made = new Viewport(desk.current!, real, readZoom(recall("zoom")), { onSize, onSettled: setSettled });
    viewport.current = made;
    setSize(made.size);
    setSettled(made.size.width);
    return () => made.destroy();
  }, []);
  useLayoutEffect(() => viewport.current!.resize(real), [real]);
  // biome-ignore lint/correctness/useExhaustiveDependencies: the place is kept whenever another issue is opened
  useLayoutEffect(() => viewport.current!.remember(), [focus]);

  useEffect(() => {
    const life = new AbortController();
    arm.current = enableDrawing(desk.current!, { onPick, onPickMark, onBox, onArmed: setArmed }, life.signal);
    return () => life.abort();
  }, [onPick, onPickMark, onBox]);

  useImperativeHandle(
    ref,
    () => ({
      reveal: ({ page, rects: [rect], badges }, instant) =>
        viewport.current!.reveal(
          page,
          rect,
          badges?.find(({ p }) => p === page),
          instant,
        ),
      zoom: (step) => viewport.current!.step(step),
      place: () => viewport.current!.share,
      restore: (place) => viewport.current!.restore(place),
      stroke: (n, far) => stroke(desk.current!.querySelectorAll(`[data-rect][data-n="${n}"]`), far),
      stamp: (n) => stamp(desk.current!.querySelectorAll(`[data-number][data-n="${n}"]`)),
    }),
    [],
  );

  const hover = hovering((target) => {
    const n = target.closest<HTMLElement>("[data-n]")?.dataset.n;
    return n ? Number(n) : null;
  }, onHover);
  const own = (n: number | null, i: number) => (marks[i].issues.some((issue) => issue.n === n) ? n : null);
  return (
    <div className={styles.pages}>
      <div className={styles.desk} ref={desk} {...hover}>
        <div className={styles.sheets} data-printed={original || undefined}>
          {pages.map((name, i) => (
            <Page
              key={i}
              p={i + 1}
              src={pageUrl(slug, name, pdf_sha)}
              paperWidth={page_w}
              paperHeight={page_h}
              dpi={dpi}
              width={settled}
              photos={photos}
              marks={marks[i]}
              focus={own(focus, i)}
              hot={own(hot, i)}
              filter={filter}
            />
          ))}
        </div>
      </div>
      <div className={styles.zoom}>
        <ZoomBar
          zoom={size.zoom}
          factor={size.width / real}
          armed={armed}
          onZoom={(step) => viewport.current!.step(step)}
          onArm={() => arm.current(!armed)}
        />
      </div>
    </div>
  );
}
