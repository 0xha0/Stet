// Small controls that are an icon or a figure alone; what they do is in the tooltip.
import type { ComponentProps } from "react";
import { cx } from "../shared/cx";
import { Icon, type IconName } from "./Icon";
import styles from "./Tool.module.css";

type ButtonProps = Omit<ComponentProps<"button">, "className">;
/** How a tool grows under a finger: `compact` where room is short, `large` where nothing else is near. */
type Finger = "compact" | "large";

/** An icon that does something. `shortcut`: the key that does the same. `framed` has a border like a button with words;
 * `mode` is filled while it is on. */
export function ToolButton({
  icon,
  label,
  shortcut,
  look,
  finger,
  ...rest
}: ButtonProps & {
  icon: IconName;
  label: string;
  shortcut?: string;
  look?: "framed" | "mode";
  finger?: Finger;
}) {
  return (
    <button
      type="button"
      className={cx(styles.tool, look && styles[look], finger && styles[finger])}
      aria-label={label}
      title={shortcut ? `${label} (${shortcut})` : label}
      {...rest}
    >
      <Icon name={icon} weight={look === "framed" ? undefined : "thin"} />
    </button>
  );
}

/** A figure that does something, among tools. */
export function ToolWord({ finger, ...rest }: ButtonProps & { finger?: Finger }) {
  return <button type="button" className={cx(styles.tool, styles.word, finger && styles[finger])} {...rest} />;
}

/** An icon that opens a list of choices. The choice goes back to what it was if `onPick` rejects. */
export function ToolSelect({
  icon,
  label,
  options,
  value,
  onPick,
}: {
  icon: IconName;
  label: string;
  options: Record<string, string>;
  value: string;
  onPick: (value: string) => Promise<unknown>;
}) {
  return (
    <span className={styles.tool}>
      <Icon name={icon} weight="thin" />
      <select
        defaultValue={value}
        aria-label={label}
        title={label}
        onChange={({ currentTarget: select }) => {
          onPick(select.value).catch(() => {
            select.value = value;
          });
        }}
      >
        {Object.entries(options).map(([key, name]) => (
          <option key={key} value={key}>
            {name}
          </option>
        ))}
      </select>
    </span>
  );
}
