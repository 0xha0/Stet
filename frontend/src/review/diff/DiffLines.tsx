import { memo } from "react";
import { cx } from "../../shared/cx";
import styles from "./DiffLines.module.css";

type Kind = "hunk" | "add" | "del" | "";

/** What each line is. The names of a file stand in two lines right above its first hunk; anywhere else a line that
 * looks like them is a changed line that itself begins with dashes or pluses. */
function kindsOf(lines: string[]): Kind[] {
  const names = (i: number) =>
    lines[i]?.startsWith("--- ") && lines[i + 1]?.startsWith("+++ ") && lines[i + 2]?.startsWith("@@");
  return lines.map((line, i) => {
    if (line.startsWith("@@") || names(i) || names(i - 1)) return "hunk";
    if (line.startsWith("+")) return "add";
    return line.startsWith("-") ? "del" : "";
  });
}

/** A line, cut in three where it was changed in part; else all of it stands in `before`. */
interface Row {
  kind: Kind;
  before: string;
  part: string;
  after: string;
}

/** How many characters two texts have in common at their beginning, and at the end of what is left. */
function commonEnds(a: string, b: string): { head: number; tail: number } {
  const short = Math.min(a.length, b.length);
  let head = 0;
  let tail = 0;
  while (head < short && a[head] === b[head]) head++;
  while (tail < short - head && a.at(-1 - tail) === b.at(-1 - tail)) tail++;
  return { head, tail };
}

/** The lines of a unified diff; where one line replaces one, the part that differs is told apart in both. */
function rowsOf(diff: string): Row[] {
  const lines = diff.split("\n");
  const kinds = kindsOf(lines);
  const rows = lines.map((line, i): Row => ({ kind: kinds[i], before: line, part: "", after: "" }));
  for (let i = 0; i < lines.length; i++) {
    const oneForOne = kinds[i] === "del" && kinds[i + 1] === "add" && kinds[i - 1] !== "del" && kinds[i + 2] !== "add";
    if (!oneForOne) continue;
    const { head, tail } = commonEnds(lines[i].slice(1), lines[i + 1].slice(1));
    for (const at of [i, i + 1]) {
      const line = lines[at];
      const from = 1 + head; // after the sign
      const to = line.length - tail;
      rows[at] = { kind: kinds[at], before: line.slice(0, from), part: line.slice(from, to), after: line.slice(to) };
    }
  }
  return rows;
}

/** The lines of a unified diff, in colour. They are many, and the page around them is drawn often. */
export const DiffLines = memo(function DiffLines({ diff }: { diff: string }) {
  return (
    <pre>
      {rowsOf(diff).map(({ kind, before, part, after }, i) => (
        <div key={i} className={cx(kind && styles[kind])}>
          {before || " "}
          {part ? <mark className={styles.part}>{part}</mark> : null}
          {after}
        </div>
      ))}
    </pre>
  );
});
