import { t } from "../../shared/i18n";
import { Button } from "../../ui/Button";
import styles from "./Problem.module.css";

/** What went wrong. One that lasts goes away by itself and has no `onClose`. */
export function Problem({ text, detail, onClose }: { text: string; detail?: string; onClose?: () => void }) {
  return (
    <div className={styles.problem} role="alert">
      <div className={styles.what}>
        <div>{text}</div>
        {detail ? (
          <details>
            <summary>{t("review.details")}</summary>
            <pre>{detail}</pre>
          </details>
        ) : null}
      </div>
      {onClose ? <Button onClick={onClose}>{t("close")}</Button> : null}
    </div>
  );
}
