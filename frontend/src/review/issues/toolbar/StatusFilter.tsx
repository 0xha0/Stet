import { cx } from "../../../shared/cx";
import { t } from "../../../shared/i18n";
import { Segmented } from "../../../ui/Segmented";
import { FILTERS, type Filter } from "../../state/model";
import styles from "./StatusFilter.module.css";

/** The statuses with how many issues each has; null while that is not known. */
export function StatusFilter({
  counts,
  value,
  onPick,
}: {
  counts: Record<Filter, number> | null;
  value: Filter;
  onPick: (filter: Filter) => void;
}) {
  const choices = FILTERS.map((key) => ({
    key,
    content: (
      <span className={cx(styles.choice, !counts?.[key] && styles.none, key === value && styles.on)} data-turn={key}>
        <span className={styles.count}>{counts?.[key]}</span>
        <span className={styles.name}>{t(`status.${key}`)}</span>
      </span>
    ),
  }));
  return <Segmented tall choices={choices} value={value} label={t("review.filter")} onPick={onPick} />;
}
