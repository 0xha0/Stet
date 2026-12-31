import { t } from "../../shared/i18n";
import { Button } from "../../ui/Button";
import { Segmented } from "../../ui/Segmented";
import type { Handing } from "../state/model";
import styles from "./HandOver.module.css";

export interface HandOverActions {
  /** Whether every reply goes to the assistant at once. */
  goLive: (live: boolean) => void;
  /** Hand over every reply that waits. */
  handOver: () => void;
}

const MODES = [
  { key: "batch" as const, content: t("handover.batch") },
  { key: "live" as const, content: t("handover.live") },
];

/** How the author's replies reach the assistant: the choice between all at once and each by itself, where they are now,
 * and the button that hands them over. It stands out once nothing is left to review. */
export function HandOver({ handing, actions }: { handing: Handing; actions: HandOverActions }) {
  const { live, stage, n, reviewed } = handing;
  const again = stage === "left" || stage === "working"; // it may have stopped before it was done
  return (
    <div className={styles.bar}>
      <div className={styles.mode}>
        <Segmented
          choices={MODES}
          value={live ? "live" : "batch"}
          label={t("handover.mode")}
          onPick={(mode) => actions.goLive(mode === "live")}
        />
      </div>
      <span className={styles.stage} aria-live="polite">
        {stage === "none" ? null : t(`handover.${stage}`, { n })}
      </span>
      {stage === "unsent" || again ? (
        <Button look={again ? "quiet" : reviewed ? "primary" : "plain"} finger onClick={actions.handOver}>
          {t(again ? "handover.again" : "handover.send")}
        </Button>
      ) : null}
    </div>
  );
}
