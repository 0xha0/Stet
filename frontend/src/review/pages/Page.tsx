import { memo, useEffect, useMemo, useRef, useState } from "react";
import { cx } from "../../shared/cx";
import { t } from "../../shared/i18n";
import type { Badge as Place, Rect } from "../../shared/types";
import { Button } from "../../ui/Button";
import { Badge } from "../common/Badge";
import { type Filter, visible } from "../state/model";
import { area, type IssueMarks, type PageMarks, spot, spread } from "./marks";
import styles from "./Page.module.css";
import { sources } from "./zoom";

interface PageProps {
  p: number;
  src: string;
  /** The size on paper, in points. */
  paperWidth: number;
  paperHeight: number;
  /** The resolutions there are of its image. */
  dpi: number[];
  /** The width it is shown in, once that has settled; the image waits for it. */
  width: number | undefined;
  /** The photos of the whole document. */
  photos: Rect[];
  marks: PageMarks;
  /** The open issue, if it has a mark on this page. */
  focus: number | null;
  /** The one under the pointer, likewise. */
  hot: number | null;
  filter: Filter;
}

/** One typeset page with its marks; it is drawn again only when something on it changed. */
export const Page = memo(function Page({
  p,
  src,
  paperWidth,
  paperHeight,
  dpi,
  width = 0,
  photos,
  marks,
  focus,
  hot,
  filter,
}: PageProps) {
  const [shown, setShown] = useState(false);
  const [plain, setPlain] = useState(""); // the request whose sharper images could not be had
  const [missing, setMissing] = useState(""); // the address that could not be had at all
  const request = `${src} ${width}`;
  const failed = missing === src;
  const sharp = plain === request ? null : { sizes: `${Math.round(width)}px`, srcSet: sources(src, paperWidth, dpi) };
  const fail = () => {
    if (sharp) return setPlain(request);
    setMissing(src);
    setShown(false);
  };
  const again = () => {
    setPlain("");
    setMissing("");
  };
  const moves = useMemo(
    () =>
      spread(
        marks.issues.flatMap(({ badges }) => badges),
        width,
        (width * paperHeight) / paperWidth,
      ),
    [marks, width, paperHeight, paperWidth],
  );
  return (
    <div
      className={styles.page}
      data-p={p}
      style={{ aspectRatio: `${paperWidth} / ${paperHeight}` }}
      aria-busy={!shown && !failed}
    >
      {/* `loading` stands before the addresses, or the image is asked for before it is known to be lazy */}
      {width && !failed ? (
        <img
          loading="lazy"
          draggable={false}
          alt={t("page.n", { n: p })}
          {...sharp}
          src={src}
          onLoad={() => setShown(true)}
          onError={fail}
          ref={(node) => {
            if (node?.complete && node.naturalWidth) setShown(true);
          }}
        />
      ) : null}
      {!shown && !failed ? <Waiting /> : null}
      {failed ? (
        <div className={styles.missing}>
          {t("page.failed")}
          <Button onClick={again}>{t("page.again")}</Button>
        </div>
      ) : null}
      {shown
        ? photos.map((photo, i) => photo.p === p && <Photo key={i} photo={photo} image={{ ...sharp, src }} />)
        : null}
      <div data-marks="" hidden={!shown}>
        {marks.issues.map((issue) => (
          <Marks
            key={issue.n}
            issue={issue}
            focused={issue.n === focus}
            hot={issue.n === hot}
            dim={!visible(issue, filter)}
            moves={moves}
          />
        ))}
        {marks.loose.map(({ key, rects }) =>
          rects.map((rect, i) => (
            <div
              key={`${key} ${i}`}
              className={cx(styles.rect, styles[rect.k], styles.loose)}
              data-mark={key}
              title={t("review.loose")}
              style={area(rect)}
            />
          )),
        )}
      </div>
    </div>
  );
});

/** `moves`: the pixels each number is moved up or down. */
const Marks = memo(function Marks({
  issue: { n, turn, news, rects, badges },
  focused,
  hot,
  dim,
  moves,
}: {
  issue: IssueMarks;
  focused: boolean;
  hot: boolean;
  dim: boolean;
  moves: Map<Place, number>;
}) {
  const on = focused && styles.focus;
  return (
    <>
      {rects.map((rect, i) => (
        <div
          key={`r${i}`}
          className={cx(styles.rect, styles[rect.k], on, dim && styles.dim, turn === "closed" && styles.settled)}
          data-rect=""
          data-focus={focused || undefined}
          data-hot={hot || undefined}
          data-n={n}
          style={area(rect)}
        />
      ))}
      {badges.map((badge, i) => (
        <div
          key={`b${i}`}
          className={cx(styles.number, on)}
          data-number=""
          data-turn={turn}
          data-news={news || undefined}
          data-hot={hot || undefined}
          data-n={n}
          style={{ ...spot(badge), translate: `0 ${Math.round(moves.get(badge) ?? 0)}px` }}
        >
          <Badge n={n} turn={turn} />
        </div>
      ))}
    </>
  );
});

/** A sign that the image is on its way; the styles hold it back for a moment from when it comes into view. */
function Waiting() {
  const sign = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const seen = new IntersectionObserver(([{ isIntersecting }]) =>
      sign.current?.classList.toggle(styles.seen, isIntersecting),
    );
    seen.observe(sign.current!);
    return () => seen.disconnect();
  }, []);
  return <div ref={sign} className={styles.waiting} aria-hidden="true" />;
}

/** A photo shown as printed over a page that is turned dark: the image of the page, cut to the photo. */
function Photo({ photo, image }: { photo: Rect; image: { src: string; srcSet?: string; sizes?: string } }) {
  const { x, y, w, h } = photo;
  return (
    <div className={styles.photo} style={area(photo)}>
      <img
        loading="lazy"
        draggable={false}
        alt=""
        {...image}
        style={area({ x: -x / w, y: -y / h, w: 1 / w, h: 1 / h })}
      />
    </div>
  );
}
