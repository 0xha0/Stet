import { type ReactNode, useEffect } from "react";
import { switchLanguage, t } from "../shared/i18n";
import { ToolSelect } from "../ui/Tool";
import { DocumentCard } from "./DocumentCard";
import styles from "./Home.module.css";
import { Setup } from "./Setup";
import { useOverview } from "./useOverview";

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className={styles.section}>
      <h2>{title}</h2>
      {children}
    </section>
  );
}

export default function Home() {
  const { overview, just, failed } = useOverview();
  const documents = overview?.documents ?? [];
  useEffect(() => {
    document.title = t("home.title");
  }, []);
  return (
    <main className={styles.home}>
      <div className={styles.head}>
        <div className={styles.brand}>
          <img src="/app/icon.svg" alt="" />
          <div>
            <h1>{t("home.title")}</h1>
            <div className={styles.full} lang="en">
              Shared TeX Editing Threads
            </div>
          </div>
        </div>
        <ToolSelect icon="globe" label={t("language.pick")} options={LANGUAGES} value={LANG} onPick={switchLanguage} />
      </div>
      <p className={styles.lead}>{t("home.lead")}</p>
      <div className={styles.failed} role="alert" hidden={!failed}>
        {t("home.failed")}
      </div>
      {documents.length ? (
        <Section title={t("home.docs")}>
          <div className={styles.documents}>
            {documents.map((entry) => (
              <DocumentCard key={entry.project} entry={entry} />
            ))}
          </div>
        </Section>
      ) : null}
      {overview ? (
        <Section title={t(documents.length ? "home.more" : "home.start")}>
          <Setup overview={overview} just={just} />
        </Section>
      ) : null}
    </main>
  );
}
