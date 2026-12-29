import { t } from "../../../shared/i18n";
import { ToolButton } from "../../../ui/Tool";
import type { Browsed } from "../../state/model";
import styles from "./Steps.module.css";

/** Previous and next issue. */
export function Steps({ browsed, onStep }: { browsed: Browsed | null; onStep: (by: 1 | -1) => void }) {
  return (
    <div className={styles.steps}>
      <ToolButton
        look="framed"
        finger="compact"
        icon="up"
        label={t("review.prev")}
        disabled={!browsed?.before}
        onClick={() => onStep(-1)}
      />
      <ToolButton
        look="framed"
        finger="compact"
        icon="down"
        label={t("review.next")}
        disabled={!browsed?.after}
        onClick={() => onStep(1)}
      />
    </div>
  );
}

/** Where the open issue stands among those found, or how many there are. */
export const Place = ({ browsed }: { browsed: Browsed }) => (
  <span className={styles.place}>
    {t(browsed.at < 0 ? "review.count" : "review.position", { i: browsed.at + 1, n: browsed.found.length })}
  </span>
);
