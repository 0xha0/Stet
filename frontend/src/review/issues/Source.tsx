import { t } from "../../shared/i18n";
import styles from "./Source.module.css";

/** The TeX source of a change, before and after. */
export function Source({ before, after }: { before: string; after: string }) {
  if (!after && !before) return null;
  return (
    <details className={styles.source}>
      <summary>{t("issue.source")}</summary>
      {before && before !== after ? <pre className={styles.before}>{before}</pre> : null}
      {after ? <pre>{after}</pre> : null}
    </details>
  );
}
