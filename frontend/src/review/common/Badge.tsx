import type { Turn } from "../../shared/types";
import styles from "./Badge.module.css";

/** The number of an issue in the colour of its status, the same on the page and in the list. */
export const Badge = ({ n, turn }: { n: number; turn: Turn }) => (
  <span className={styles.badge} data-turn={turn}>
    {n}
  </span>
);
