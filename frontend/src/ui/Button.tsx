import type { ComponentProps } from "react";
import { cx } from "../shared/cx";
import styles from "./Button.module.css";

type ButtonLook = "plain" | "primary" | "subtle" | "quiet" | "done";

/** A button with words on it. `primary` stands out, `subtle` steps back until it is pointed at, `quiet` is a word in a
 * line of text, `done` has just worked. `finger`: as high as a finger needs on a touch screen. */
export function Button({
  look = "plain",
  size,
  finger,
  ...rest
}: Omit<ComponentProps<"button">, "className"> & { look?: ButtonLook; size?: "large"; finger?: boolean }) {
  return (
    <button
      type="button"
      className={cx(styles.button, size && styles[size], look !== "plain" && styles[look], finger && styles.finger)}
      {...rest}
    />
  );
}
