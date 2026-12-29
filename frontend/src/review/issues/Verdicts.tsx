import { t } from "../../shared/i18n";
import { Button } from "../../ui/Button";
import type { Given } from "../state/model";
import styles from "./Verdicts.module.css";

function lookOf(key: Given, lead: Given | null) {
  if (key === lead) return "primary";
  return key === "hold" ? "subtle" : "plain";
}

/** The verdicts that can be given now. `lead` stands out; `sending`: the one on its way. */
export function Verdicts({
  verdicts,
  lead,
  sending,
  disabled,
  onGive,
}: {
  verdicts: Given[];
  lead: Given | null;
  sending?: string;
  disabled: boolean;
  onGive: (verdict: Given) => void;
}) {
  return (
    <div className={styles.verdicts}>
      {verdicts.map((key) => {
        const button = (
          <Button
            key={key}
            size="large"
            finger
            look={lookOf(key, lead)}
            title={t(`verdict.${key}.effect`)}
            disabled={disabled}
            aria-busy={sending === key || undefined}
            onClick={() => onGive(key)}
          >
            {t(`verdict.${key}`)}
          </Button>
        );
        return key === "hold" ? (
          <span key={key} className={styles.aside}>
            {button}
          </span>
        ) : (
          button
        );
      })}
    </div>
  );
}
