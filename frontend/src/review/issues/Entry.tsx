import { useState } from "react";
import { cx } from "../../shared/cx";
import { dots, shortTime, t } from "../../shared/i18n";
import type { Entry as Said } from "../../shared/types";
import { Button } from "../../ui/Button";
import { Icon } from "../../ui/Icon";
import { Inline, plain, RichText } from "../../ui/RichText";
import styles from "./Entry.module.css";
import { Note } from "./Note";

/** What a reply is: the verdict of the author, or the version the assistant wrote it for. */
function tagOf({ actor, decision, version }: Said): string {
  if (actor === "user") return t(`verdict.${decision || "none"}`);
  return version ? t("version", { n: version }) : t("entry.reply");
}

/** One reply; a verdict given without words is a line. `since`: the version the one before was written for, if this one
 * came with a newer. `folded`: a long one starts with its first two lines; it is not folded later, under the eyes of
 * the author. `news`: it came in while its issue was open. `question`: whether to show what the assistant asked in it. */
export function Entry({
  entry,
  since,
  news,
  folded,
  question,
  onRetract,
  onDiff,
  onUnfold,
}: {
  entry: Said;
  since: number;
  news: boolean;
  folded: boolean;
  question: boolean;
  onRetract?: () => void;
  onDiff: () => void;
  onUnfold: () => void;
}) {
  const [whole, setWhole] = useState(!folded);
  const { actor, version, decision, pick } = entry;
  const own = actor === "user";
  const when = shortTime(entry.ts);
  const text = entry.text ?? "";
  const retract = onRetract ? (
    <Button look="quiet" onClick={onRetract}>
      {t("entry.retract")}
    </Button>
  ) : null;
  if (entry.event) return <Note icon="ok">{dots(t(`event.${entry.event}`), t("version", { n: version }), when)}</Note>;
  if (!text && !pick) {
    const turn = decision === "ok" ? "closed" : "hold";
    return (
      <Note icon={decision === "ok" ? "ok" : "hold"} turn={turn}>
        {dots(t(`status.${turn}`), when)}
        {retract}
      </Note>
    );
  }
  const short = !whole && (text.length > 90 || text.split("\n").length > 3);
  return (
    <div className={cx(styles.entry, own && styles.user, news && styles.news, short && styles.short)}>
      <div className={styles.head}>
        <span className={styles.spoken}>{t("said", { label: t(`actor.${actor}`), text: "" })}</span>
        <span className={styles.tag}>
          {own && decision ? <Icon name={decision} /> : null}
          {dots(news && t("entry.new"), tagOf(entry))}
        </span>
        {since ? (
          <Button look="quiet" title={t("versions", { from: since, to: version })} onClick={onDiff}>
            {t("entry.diff")}
          </Button>
        ) : null}
        {retract}
        <time>{when}</time>
      </div>
      {pick ? (
        <div className={cx(styles.body, styles.key)}>
          <Inline text={pick.label} />
        </div>
      ) : null}
      {text ? <div className={styles.body}>{short ? plain(text) : <RichText text={text} />}</div> : null}
      {question && entry.ask ? (
        <div className={cx(styles.body, styles.key)}>
          <Inline text={entry.ask.question} />
        </div>
      ) : null}
      {short ? (
        <div className={styles.more}>
          <Button
            look="quiet"
            onClick={() => {
              onUnfold();
              setWhole(true);
            }}
          >
            {t("entry.more")}
          </Button>
        </div>
      ) : null}
    </div>
  );
}
