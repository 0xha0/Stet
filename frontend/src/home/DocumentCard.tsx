import { memo } from "react";
import { pageUrl, projectUrl } from "../shared/api";
import { shortTime, t } from "../shared/i18n";
import { type DocumentEntry, TURNS } from "../shared/types";
import { Icon } from "../ui/Icon";
import styles from "./DocumentCard.module.css";

function Counts({ entry }: { entry: DocumentEntry }) {
  if (entry.error) return t("home.doc.error", { error: entry.error });
  const turns = TURNS.filter((turn) => entry[turn]);
  if (!turns.length) return t("home.doc.empty");
  return turns.map((turn) => <span key={turn} data-turn={turn}>{`${t(`status.${turn}`)} ${entry[turn]}`}</span>);
}

function Built({ entry: { built_at, version } }: { entry: DocumentEntry }) {
  return (
    <div className={styles.when}>
      {built_at ? t("version.built", { n: version ?? "", when: shortTime(built_at) }) : t("home.doc.unbuilt")}
    </div>
  );
}

/** One document of the list, known by its first page. */
export const DocumentCard = memo(function DocumentCard({ entry }: { entry: DocumentEntry }) {
  const { project, title, source, cover, pdf_sha, page_w, page_h, error } = entry;
  return (
    <a className={styles.card} href={projectUrl(project)}>
      <div className={styles.sheet} style={{ aspectRatio: cover ? `${page_w} / ${page_h}` : "210 / 297" }}>
        {cover ? <img src={pageUrl(project, cover, pdf_sha ?? "")} alt="" /> : null}
      </div>
      <div>
        <div className={styles.name}>{title || project}</div>
        <div className={styles.path}>
          <bdi>{source}</bdi>
        </div>
        <div className={styles.counts}>
          <Counts entry={entry} />
        </div>
        {error ? null : <Built entry={entry} />}
      </div>
      <span className={styles.go}>
        <Icon name="forward" />
      </span>
    </a>
  );
});
