import type { Ref } from "react";
import { cx } from "../../shared/cx";
import { dots, t } from "../../shared/i18n";
import type { LooseMark } from "../../shared/types";
import styles from "./Unfiled.module.css";

/** The marks that belong to no issue yet. `shown`: the one picked on a page; `ref`: its row. */
export function Unfiled({
  marks,
  open,
  shown,
  onOpen,
  onPick,
  ref,
}: {
  marks: LooseMark[];
  open: boolean;
  shown: string | null;
  onOpen: (open: boolean) => void;
  onPick: (mark: LooseMark) => void;
  ref?: Ref<HTMLButtonElement>;
}) {
  return (
    <details className={styles.unfiled} open={open} onToggle={(event) => onOpen(event.currentTarget.open)}>
      <summary>{t("review.unfiled", { n: marks.length })}</summary>
      <div className={styles.how}>{t("review.unfiled.how")}</div>
      {marks.map((mark) => (
        <button
          key={mark.key}
          type="button"
          ref={mark.key === shown ? ref : undefined}
          className={cx(styles.mark, mark.key === shown && styles.shown)}
          onClick={() => onPick(mark)}
        >
          <span className={styles.text}>{mark.text}</span>
          <span>{dots(mark.label || mark.macro, `${mark.file}:${mark.line}`)}</span>
        </button>
      ))}
    </details>
  );
}
