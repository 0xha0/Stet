import { t } from "../../shared/i18n";
import { Popover } from "../../ui/Overlay";
import { DECISIONS } from "../state/model";
import styles from "./KeyList.module.css";

const KEYS = [
  ["J / K", "keys.step"],
  ["1 – 4", "keys.pick"],
  ["C", "keys.write"],
  ["⌘↩ / Ctrl ↩", "keys.send"],
  ...DECISIONS.map(({ key, shortcut }) => [shortcut.toUpperCase(), `verdict.${key}`] as const),
  ["⌘Z / Ctrl Z", "keys.undo"],
  ["/", "review.search"],
  ["+ / − / 0", "keys.zoom"],
  ["Esc", "keys.leave"],
] as const;

/** The word that opens the list of shortcuts. */
export const KeyList = () => (
  <Popover label={t("keys")}>
    <dl className={styles.keys}>
      {KEYS.map(([key, what]) => [
        <dt key={key}>
          <kbd>{key}</kbd>
        </dt>,
        <dd key={what}>{t(what)}</dd>,
      ])}
    </dl>
  </Popover>
);
