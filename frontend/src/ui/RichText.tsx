import { memo, type ReactElement, type ReactNode } from "react";
import styles from "./RichText.module.css";

/** What a reply can be made of. The text is never read as HTML; anything not listed here shows as it was written. */
type Block =
  | { kind: "text"; text: string }
  | { kind: "heading"; text: string }
  | { kind: "code"; text: string }
  | { kind: "quote"; blocks: Block[] }
  | { kind: "list"; start: number | null; items: Block[][] };

const FENCE = /^\s*```/;
const QUOTE = /^\s*>\s?/;
const HEADING = /^#{1,6}\s+(?=\S)/;
const ITEM = /^(\s*)(?:[-*•]|(\d{1,3})[.)])\s+(?=\S)/;
/** Code between backticks, or bold. TeX writes quotation marks as `one' and ``two''; those are left alone. */
const INLINE = /(?<!`)(`{1,2})(?=\S)((?:(?!''|\n|`).)+)(?<=\S)\1(?!`)|\*\*(?=\S)([^\n]+?)(?<=\S)\*\*/g;

const indent = (line: string) => line.length - line.trimStart().length;
/** Whether a line ends the paragraph above it; only a list that begins at one does, not a number that a line happens to
 * begin with. */
function interrupts(line: string): boolean {
  const item = ITEM.exec(line);
  return (
    !line.trim() ||
    FENCE.test(line) ||
    QUOTE.test(line) ||
    HEADING.test(line) ||
    Boolean(item && (item[2] ?? "1") === "1")
  );
}

export function parse(text: string): Block[] {
  const lines = text.split("\n");
  const blocks: Block[] = [];
  let i = 0;
  const take = (more: (line: string) => boolean) => {
    const from = i;
    while (i < lines.length && more(lines[i])) i++;
    return lines.slice(from, i);
  };
  /** Read the list that begins with an item at this line; the items at the same depth with a sign of the same kind
   * belong to it. */
  const takeList = (begin: RegExpExecArray): Block => {
    const depth = begin[1].length;
    const ordered = begin[2] !== undefined;
    const nextItem = () => {
      const found = i < lines.length ? ITEM.exec(lines[i]) : null;
      return found && found[1].length === depth && (found[2] !== undefined) === ordered ? found : null;
    };
    const deeper = (at: number) => at < lines.length && indent(lines[at]) > depth;
    const items: Block[][] = [];
    for (let item = nextItem(); item; item = nextItem()) {
      const first = lines[i++].slice(item[0].length);
      const rest = take((line) => deeper(line.trim() ? i : i + 1));
      const inner = Math.min(...rest.filter((line) => line.trim()).map(indent));
      items.push(parse([first, ...rest.map((line) => line.slice(inner))].join("\n")));
      // empty lines between two items do not end the list
      while (i + 1 < lines.length && !lines[i].trim() && ITEM.exec(lines[i + 1])?.[1].length === depth) i++;
    }
    return { kind: "list", start: ordered ? Number(begin[2]) : null, items };
  };
  while (i < lines.length) {
    const line = lines[i];
    const item = ITEM.exec(line);
    if (!line.trim()) i++;
    else if (FENCE.test(line)) {
      i++;
      blocks.push({ kind: "code", text: take((next) => !FENCE.test(next)).join("\n") });
      i++;
    } else if (QUOTE.test(line)) {
      const quoted = take((next) => QUOTE.test(next)).map((next) => next.replace(QUOTE, ""));
      blocks.push({ kind: "quote", blocks: parse(quoted.join("\n")) });
    } else if (HEADING.test(line)) {
      blocks.push({ kind: "heading", text: line.replace(HEADING, "") });
      i++;
    } else if (item) {
      blocks.push(takeList(item));
    } else {
      i++;
      blocks.push({ kind: "text", text: [line, ...take((next) => !interrupts(next))].join("\n") });
    }
  }
  return blocks;
}

/** A line without the signs of code and bold words. */
const unmarked = (text: string): string =>
  text.replace(INLINE, (_, __, code?: string, bold?: string) => code ?? unmarked(bold!));

/** The text in one line and without its signs, for places that show only its beginning. */
export const plain = (text: string) =>
  unmarked(
    text.replace(/^\s*```.*$/gm, "").replace(new RegExp(`${QUOTE.source}|${HEADING.source}|${ITEM.source}`, "gm"), ""),
  )
    .replace(/\s+/g, " ")
    .trim();

export function Inline({ text }: { text: string }) {
  const parts: ReactNode[] = [];
  let from = 0;
  for (const found of text.matchAll(INLINE)) {
    const [whole, , code, bold] = found;
    parts.push(
      text.slice(from, found.index),
      code !== undefined ? (
        <code key={found.index}>{code}</code>
      ) : (
        <b key={found.index}>
          <Inline text={bold} />
        </b>
      ),
    );
    from = found.index + whole.length;
  }
  return (
    <>
      {parts}
      {text.slice(from)}
    </>
  );
}

function Blocks({ blocks }: { blocks: Block[] }) {
  return blocks.map((block, i) => <OneBlock key={i} block={block} />);
}

function OneBlock({ block }: { block: Block }): ReactElement {
  switch (block.kind) {
    case "text":
      return (
        <p>
          <Inline text={block.text} />
        </p>
      );
    case "heading":
      return (
        <p className={styles.heading}>
          <Inline text={block.text} />
        </p>
      );
    case "code":
      return <pre>{block.text}</pre>;
    case "quote":
      return (
        <blockquote>
          <Blocks blocks={block.blocks} />
        </blockquote>
      );
    case "list": {
      const items = block.items.map((item, i) => (
        <li key={i}>
          {item.length === 1 && item[0].kind === "text" ? <Inline text={item[0].text} /> : <Blocks blocks={item} />}
        </li>
      ));
      return block.start === null ? <ul>{items}</ul> : <ol start={block.start}>{items}</ol>;
    }
  }
}

/** A reply with its lists, quotes, code and bold words. */
export const RichText = memo(function RichText({ text }: { text: string }) {
  return (
    <div className={styles.rich}>
      <Blocks blocks={parse(text)} />
    </div>
  );
});
