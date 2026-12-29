import { t } from "../../shared/i18n";
import { ToolButton, ToolWord } from "../../ui/Tool";
import styles from "./ZoomBar.module.css";
import { LARGEST, SMALLEST, type Zoom } from "./zoom";

/** The buttons that lie over the pages: draw a box, for hands without a mouse, and the size of the pages. */
export function ZoomBar({
  zoom,
  factor,
  armed,
  onZoom,
  onArm,
}: {
  zoom: Zoom;
  /** the factor of the real size, also while the pages fit the width */
  factor: number;
  armed: boolean;
  onZoom: (step: 1 | -1 | 0) => void;
  onArm: () => void;
}) {
  return (
    <div className={styles.bar} role="group" aria-label={t("zoom.label")}>
      <span className={styles.arm}>
        <ToolButton look="mode" finger="large" icon="box" label={t("box.draw")} aria-pressed={armed} onClick={onArm} />
      </span>
      <ToolButton
        finger="large"
        icon="minus"
        label={t("zoom.out")}
        shortcut="−"
        disabled={factor <= SMALLEST}
        onClick={() => onZoom(-1)}
      />
      <ToolWord finger="large" aria-pressed={zoom === null} title={`${t("zoom.fit")} (0)`} onClick={() => onZoom(0)}>
        {Math.round(factor * 100)}%
      </ToolWord>
      <ToolButton
        finger="large"
        icon="plus"
        label={t("zoom.in")}
        shortcut="+"
        disabled={factor >= LARGEST}
        onClick={() => onZoom(1)}
      />
    </div>
  );
}
