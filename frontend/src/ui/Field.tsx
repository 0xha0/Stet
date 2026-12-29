import type { ComponentProps, KeyboardEvent, Ref } from "react";
import { isComposing } from "../shared/composing";
import { cx } from "../shared/cx";
import styles from "./Field.module.css";
import { Icon } from "./Icon";
import { ToolButton } from "./Tool";

export function TextInput(props: Omit<ComponentProps<"input">, "className">) {
  return <input type="text" spellCheck={false} autoComplete="off" className={styles.field} {...props} />;
}

/** A field for text of any length; it grows with it. */
export function TextArea(props: Omit<ComponentProps<"textarea">, "className">) {
  return <textarea rows={1} className={cx(styles.field, styles.area)} {...props} />;
}

/** A search as it is typed. Enter and Escape are meant for it alone. */
export function SearchField({
  value,
  label,
  hint,
  closeLabel,
  onChange,
  onEnter,
  onClose,
  ref,
}: {
  value: string;
  label: string;
  hint: string;
  closeLabel: string;
  onChange: (value: string) => void;
  onEnter: () => void;
  onClose: () => void;
  ref?: Ref<HTMLInputElement>;
}) {
  const press = (event: KeyboardEvent) => {
    if ((event.key !== "Escape" && event.key !== "Enter") || isComposing(event.nativeEvent)) return;
    event.nativeEvent.stopPropagation();
    event.preventDefault();
    if (event.key === "Escape") onClose();
    else onEnter();
  };
  return (
    <div className={styles.search}>
      <Icon name="search" />
      <TextInput
        ref={ref}
        type="search"
        autoFocus
        aria-label={label}
        placeholder={hint}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={press}
      />
      <ToolButton icon="close" label={closeLabel} onClick={onClose} />
    </div>
  );
}
