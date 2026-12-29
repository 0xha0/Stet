import { type Ref, useImperativeHandle, useRef, useState } from "react";
import type { DiffQuery } from "../../shared/api";
import { dots, t } from "../../shared/i18n";
import { Dialog } from "../../ui/Overlay";
import { DiffLines } from "./DiffLines";

/** Two versions of a file. */
export interface FileRange {
  from: number;
  to: number;
  file: string;
}
export interface DiffDialogHandle {
  show(range: FileRange): Promise<void>;
}

/** The differences of a file between two versions, over the page. */
export function DiffDialog({
  load,
  onFail,
  ref,
}: {
  load: (query: DiffQuery) => Promise<string>;
  onFail: (error: unknown) => void;
  ref: Ref<DiffDialogHandle>;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [shown, setShown] = useState({ title: "", diff: "" });
  useImperativeHandle(
    ref,
    () => ({
      async show({ from, to, file }) {
        let diff: string;
        try {
          diff = await load({ a: from, b: to, file });
        } catch (error) {
          return onFail(error);
        }
        setShown({ title: dots(t("versions", { from, to }), file), diff: diff || t("diff.none") });
        dialog.current?.showModal();
      },
    }),
    [load, onFail],
  );
  return (
    <Dialog title={shown.title} ref={dialog}>
      <DiffLines diff={shown.diff} />
    </Dialog>
  );
}
