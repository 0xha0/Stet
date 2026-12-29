import { shortTime, t } from "../../shared/i18n";
import type { View } from "../../shared/types";
import { Button } from "../../ui/Button";
import { Icon } from "../../ui/Icon";
import { ToolButton, ToolSelect } from "../../ui/Tool";
import styles from "./Header.module.css";

interface HeaderActions {
  build: () => void;
  switchLanguage: (language: string) => Promise<void>;
}

/** The document and the version that is shown, and how the page looks. `stale`: the source is newer than the pages;
 * `original`: the pages keep their colours in the dark. */
export function Header({
  document,
  stale,
  building,
  original,
  onOriginal,
  actions,
}: {
  document: View | null;
  stale: boolean;
  building: boolean;
  original: boolean;
  onOriginal: (original: boolean) => void;
  actions: HeaderActions;
}) {
  return (
    <header className={styles.header}>
      <a href="/" className={styles.back}>
        <Icon name="back" />
        {t("review.back")}
      </a>
      <h1 className={styles.title}>{document?.title}</h1>
      <span className={styles.version}>
        {document?.built ? t("version.built", { n: document.version, when: shortTime(document.built_at) }) : ""}
      </span>
      {document && (stale || !document.built) ? (
        <span className={styles.stale}>
          {stale ? <span className={styles.why}>{t("review.stale")}</span> : null}{" "}
          <Button disabled={building} onClick={actions.build}>
            {t(building ? "review.rebuilding" : "review.rebuild")}
          </Button>
        </span>
      ) : null}
      <span className={styles.paper}>
        <ToolButton
          icon={original ? "moon" : "sun"}
          label={t(original ? "review.paper.dark" : "review.paper.original")}
          onClick={() => onOriginal(!original)}
        />
      </span>
      <ToolSelect
        icon="globe"
        label={t("language.pick")}
        options={LANGUAGES}
        value={LANG}
        onPick={actions.switchLanguage}
      />
    </header>
  );
}
