import { cx } from "../../../shared/cx";
import { t } from "../../../shared/i18n";
import { Segmented } from "../../../ui/Segmented";
import { type Browsed, FILTERS, type Filter } from "../../state/model";
import styles from "./StatusFilter.module.css";

/** The statuses with how many issues each has, once that is known, and a dot where a reply came in. */
export function StatusFilter({
  browsed,
  value,
  onPick,
}: {
  browsed: Browsed | null;
  value: Filter;
  onPick: (filter: Filter) => void;
}) {
  const choices = FILTERS.map((key) => ({
    key,
    content: (
      <span
        className={cx(styles.choice, !browsed?.counts[key] && styles.none, key === value && styles.on)}
        data-turn={key}
      >
        <span className={styles.count} data-news={browsed?.newsIn.has(key) || undefined}>
          {browsed?.counts[key]}
        </span>
        <span className={styles.name}>{t(`status.${key}`)}</span>
      </span>
    ),
  }));
  return <Segmented tall choices={choices} value={value} label={t("review.filter")} onPick={onPick} />;
}
