import { type Message, t } from "../../shared/i18n";
import { CopyBox } from "../../ui/CopyBox";
import type { Filter } from "../state/model";
import styles from "./Empty.module.css";

/** How to set the assistant to work on the issues that wait for it. */
export const Waiting = ({ project, n, what }: { project: string; n: number; what: Message }) => (
  <div className={styles.empty}>
    {t(what, { n })}
    <div className={styles.prompt}>
      <CopyBox text={t("prompt.inbox", { project })} />
    </div>
  </div>
);

/** Why the list shows no issue. `waiting`: how many the assistant is to work on. Unless it comes for them by itself,
 * the author has to send it a message. */
export function Empty({
  project,
  built,
  filter,
  query,
  waiting,
  comes,
}: {
  project: string;
  built: boolean;
  filter: Filter;
  query: string;
  waiting: number;
  comes: boolean;
}) {
  if (built && !query && filter === "user" && waiting && !comes)
    return <Waiting project={project} n={waiting} what="review.none.waiting" />;
  let why: Message = filter === "user" ? "review.none.user" : "review.none";
  if (query) why = "review.search.none";
  if (!built) why = "review.unbuilt";
  return <div className={styles.empty}>{t(why, { query })}</div>;
}
