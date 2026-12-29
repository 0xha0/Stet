import { t } from "../../shared/i18n";
import { Button } from "../../ui/Button";
import styles from "./Tip.module.css";

/** That a box can be drawn on the pages; for those who have not done it yet. */
export function Tip({ onKnown }: { onKnown: () => void }) {
  return (
    <div className={styles.tip}>
      <span>{t(matchMedia("(pointer: coarse)").matches ? "review.tip.touch" : "review.tip")}</span>
      <Button look="quiet" onClick={onKnown}>
        {t("review.tip.ok")}
      </Button>
    </div>
  );
}
