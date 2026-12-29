import type { CSSProperties, ReactNode } from "react";
import { cx } from "../shared/cx";
import styles from "./Segmented.module.css";

export interface Choice<K extends string> {
  key: K;
  content: ReactNode;
}

/** A row of choices, one of them on. `tall`: each has a figure above its word. */
export function Segmented<K extends string>({
  choices,
  value,
  label,
  tall,
  onPick,
}: {
  choices: Choice<K>[];
  value: K;
  label: string;
  tall?: boolean;
  onPick: (key: K) => void;
}) {
  const place = { "--of": choices.length, "--i": choices.findIndex(({ key }) => key === value) } as CSSProperties;
  return (
    <nav className={cx(styles.row, tall && styles.tall)} style={place} aria-label={label}>
      {choices.map(({ key, content }) => (
        <button key={key} type="button" aria-pressed={key === value} onClick={() => onPick(key)}>
          {content}
        </button>
      ))}
    </nav>
  );
}
