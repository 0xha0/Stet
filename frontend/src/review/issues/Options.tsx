import { cx } from "../../shared/cx";
import { dots, t } from "../../shared/i18n";
import type { Ask } from "../../shared/types";
import { Inline } from "../../ui/RichText";
import styles from "./Options.module.css";

/** What the assistant asks, with its answers; `sending`: the one on its way. */
export function Options({
  ask,
  sending,
  disabled,
  onPick,
}: {
  ask: Ask;
  sending?: string;
  disabled: boolean;
  onPick: (label: string) => void;
}) {
  return (
    <div className={styles.options}>
      <div className={styles.question}>
        <Inline text={ask.question} />
      </div>
      {ask.options.map(({ label, detail, recommended }, i) => (
        <button
          key={label}
          type="button"
          className={cx(styles.option, recommended && styles.best)}
          disabled={disabled}
          aria-busy={sending === label || undefined}
          onClick={() => onPick(label)}
        >
          <span className={styles.number}>{i + 1}</span>
          <span className={styles.label}>
            <Inline text={label} />
          </span>
          <span className={styles.detail}>
            <Inline text={dots(recommended && t("verdict.pick.best"), detail)} />
          </span>
        </button>
      ))}
    </div>
  );
}
