import { useEffect, useState } from "react";
import type { DiffQuery } from "../../shared/api";
import { t } from "../../shared/i18n";
import type { Issue } from "../../shared/types";
import { Button } from "../../ui/Button";
import { DiffLines } from "../diff/DiffLines";
import styles from "./Changed.module.css";

/** That the text of an issue confirmed earlier changed since, and how. */
export function Changed({
  issue,
  version,
  loadDiff,
  onDiff,
}: {
  issue: Issue;
  version: number;
  loadDiff: (query: DiffQuery) => Promise<string>;
  onDiff: (from: number) => void;
}) {
  const from = issue.verdict?.version ?? 0;
  const differs = from > 0 && from !== version;
  const [diff, setDiff] = useState("");
  useEffect(() => {
    if (!differs) return;
    let current = true;
    loadDiff({ a: from, b: version, issue: issue.n }).then(
      (text) => {
        if (current) setDiff(text);
      },
      () => {},
    );
    return () => {
      current = false;
    };
  }, [loadDiff, differs, from, version, issue.n]);
  return (
    <div className={styles.changed}>
      <b>{t(issue.lost ? "issue.changed.lost" : "issue.changed")}</b>{" "}
      {differs ? (
        <Button look="quiet" onClick={() => onDiff(from)}>
          {t("issue.changed.diff")}
        </Button>
      ) : null}
      {differs && diff ? (
        <DiffLines
          diff={diff
            .split("\n")
            .filter((line) => !line.startsWith("@@"))
            .join("\n")}
        />
      ) : null}
    </div>
  );
}
