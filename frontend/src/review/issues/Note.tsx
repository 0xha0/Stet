import type { ReactNode } from "react";
import type { Turn } from "../../shared/types";
import { Icon, type IconName } from "../../ui/Icon";
import styles from "./Note.module.css";

/** Something that happened in a thread, in one line; `turn` gives it the colour of a status. */
export const Note = ({ icon, turn, children }: { icon: IconName; turn?: Turn; children: ReactNode }) => (
  <div className={styles.note} data-turn={turn}>
    <span className={styles.dot}>
      <Icon name={icon} weight="bold" />
    </span>
    {children}
  </div>
);
