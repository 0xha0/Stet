// What opens over the page.
import { type ReactNode, type Ref, useEffect, useId, useImperativeHandle, useRef } from "react";
import { cx } from "../shared/cx";
import { t } from "../shared/i18n";
import { Button } from "./Button";
import styles from "./Overlay.module.css";

const overlays = new Set<Element>();
/** Whether something lies over the page; the keys are meant for it then. */
export const isCovered = () => [...overlays].some((overlay) => overlay.matches("dialog[open], :popover-open"));

function useOverlay<E extends Element>() {
  const node = useRef<E>(null);
  useEffect(() => {
    const overlay = node.current!;
    overlays.add(overlay);
    return () => {
      overlays.delete(overlay);
    };
  }, []);
  return node;
}

/** A dialog over the page, named by its title; opened with `showModal` of the element in `ref`. */
export function Dialog({ title, children, ref }: { title: string; children: ReactNode; ref: Ref<HTMLDialogElement> }) {
  const id = useId();
  const node = useOverlay<HTMLDialogElement>();
  useImperativeHandle(ref, () => node.current!, [node]);
  return (
    <dialog ref={node} aria-labelledby={id} className={cx(styles.overlay, styles.dialog)}>
      <form method="dialog">
        <span id={id}>{title}</span>
        <Button type="submit">{t("close")}</Button>
      </form>
      {children}
    </dialog>
  );
}

/** A word that opens what belongs to it in the middle of the page, until the next click elsewhere. */
export function Popover({ label, children }: { label: string; children: ReactNode }) {
  const id = useId();
  const node = useOverlay<HTMLDivElement>();
  return (
    <>
      <Button look="quiet" popoverTarget={id}>
        {label}
      </Button>
      <div ref={node} id={id} popover="auto" className={cx(styles.overlay, styles.popover)}>
        {children}
      </div>
    </>
  );
}
