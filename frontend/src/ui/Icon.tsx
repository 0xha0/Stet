import { cx } from "../shared/cx";
import styles from "./Icon.module.css";

const PATHS = {
  ok: "M3.5 8.6l3 3 6-7",
  pick: "M3.5 8.6l3 3 6-7",
  fix: "M10.4 3.2l2.4 2.4-7.2 7.2-3.1.7.7-3.1z",
  talk: "M4 3h8a1.5 1.5 0 0 1 1.5 1.5v5A1.5 1.5 0 0 1 12 11H7.2L4 13.4V11a1.5 1.5 0 0 1-1.5-1.5v-5A1.5 1.5 0 0 1 4 3z",
  hold: "M6 4v8M10 4v8",
  up: "M4 10l4-4 4 4",
  down: "M4 6l4 4 4-4",
  back: "M10 4L6 8l4 4",
  forward: "M6 4l4 4-4 4",
  copy: "M6 6h7v7H6zM3.5 10V3.5H10",
  sun: "M8 5.2a2.8 2.8 0 1 0 0 5.6a2.8 2.8 0 1 0 0-5.6M8 1.4v1.2M8 13.4v1.2M1.4 8h1.2M13.4 8h1.2M3.3 3.3l.9.9M11.8 11.8l.9.9M12.7 3.3l-.9.9M4.2 11.8l-.9.9",
  moon: "M13.4 9.6A5.8 5.8 0 0 1 6.4 2.6 5.8 5.8 0 1 0 13.4 9.6z",
  globe:
    "M8 1.9a6.1 6.1 0 1 0 0 12.2a6.1 6.1 0 1 0 0-12.2M1.9 8h12.2M8 1.9c3.6 3.7 3.6 8.5 0 12.2M8 1.9c-3.6 3.7-3.6 8.5 0 12.2",
  plus: "M8 3.5v9M3.5 8h9",
  minus: "M3.5 8h9",
  box: "M13.5 7.6V3.5h-11v9h5.4M11.9 9.9v4.4M9.7 12.1h4.4",
  search: "M7 2.6a4.4 4.4 0 1 0 0 8.8a4.4 4.4 0 1 0 0-8.8M10.3 10.3l3.2 3.2",
  close: "M4.4 4.4l7.2 7.2M11.6 4.4l-7.2 7.2",
};
export type IconName = keyof typeof PATHS;

/** `drawn`: the line is drawn before the author's eyes when the sign appears. */
export function Icon({ name, weight, drawn }: { name: IconName; weight?: "thin" | "bold"; drawn?: "quick" | "slow" }) {
  return (
    <svg
      viewBox="0 0 16 16"
      className={cx(styles.icon, weight && styles[weight], drawn && styles[drawn])}
      aria-hidden="true"
    >
      <path d={PATHS[name]} />
    </svg>
  );
}
