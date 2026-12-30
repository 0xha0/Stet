import { useEffect, useRef, useState } from "react";
import { cx } from "../shared/cx";
import { t } from "../shared/i18n";
import { runsOn } from "../shared/system";
import { Button } from "./Button";
import styles from "./CopyBox.module.css";
import { Icon } from "./Icon";

const WORDS = { rest: "copy", done: "copy.done", manual: "copy.manual" } as const;

/** A text the author hands to the assistant, with a button that copies it. */
export function CopyBox({ text, code = false }: { text: string; code?: boolean }) {
  const [outcome, setOutcome] = useState<{ of: string; is: "done" | "manual" } | null>(null);
  const span = useRef<HTMLSpanElement>(null);
  const state = outcome?.of === text ? outcome.is : "rest"; // another text has not been copied yet

  useEffect(() => {
    if (outcome?.is !== "done") return;
    const timer = setTimeout(() => setOutcome(null), 2000);
    return () => clearTimeout(timer);
  }, [outcome]);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      // some embedded browsers refuse the clipboard but still copy a selection
      getSelection()?.selectAllChildren(span.current!);
      if (!document.execCommand("copy")) return setOutcome({ of: text, is: "manual" });
      getSelection()?.removeAllRanges();
    }
    setOutcome({ of: text, is: "done" });
  };

  const done = state === "done";
  return (
    <div className={cx(styles.box, code && styles.code, done && styles.done)}>
      <pre>
        <span ref={span}>{text}</span>
      </pre>
      <div className={styles.corner}>
        <Button look={done ? "done" : "plain"} aria-live="polite" onClick={copy}>
          <Icon name={done ? "ok" : "copy"} drawn={done ? "quick" : undefined} />
          {t(WORDS[state], { key: runsOn("Mac") ? "⌘C" : "Ctrl C" })}
        </Button>
      </div>
    </div>
  );
}
