import { t } from "../../../shared/i18n";
import type { Notice } from "../../state/model";
import styles from "./Toast.module.css";

/** What was just done, for a while. */
export function Toast({ notice: { n, what, undoable, shown }, onUndo }: { notice: Notice; onUndo: () => void }) {
  return (
    <div className={styles.toast} role="status" hidden={!shown}>
      <span>{t("toast.issue", { n, what: t(what) })}</span>
      {undoable ? (
        <button type="button" onClick={onUndo}>
          {t("toast.undo")}
        </button>
      ) : null}
    </div>
  );
}
