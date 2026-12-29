import { render } from "@testing-library/react";
import { expect, test } from "vitest";
import { parse, plain, RichText } from "./RichText";

const html = (text: string) => render(<RichText text={text} />).container.querySelector(".rich")!.innerHTML;

test("lists, also nested and right below a sentence", () => {
  expect(html("Two things:\n- one\n- two\n  still two\n  1. deep\n\nAfter")).toBe(
    '<p>Two things:</p><ul><li>one</li><li><p>two\nstill two</p><ol start="1"><li>deep</li></ol></li></ul><p>After</p>',
  );
  expect(html("3. three\n\n4. four")).toBe('<ol start="3"><li>three</li><li>four</li></ol>');
});

test("code, quotes and bold words", () => {
  expect(html("Use `\\revised{a}` and **not `\\sout`**")).toBe(
    "<p>Use <code>\\revised{a}</code> and <b>not <code>\\sout</code></b></p>",
  );
  expect(html("> old\n> text\nnew")).toBe("<blockquote><p>old\ntext</p></blockquote><p>new</p>");
  expect(html("```latex\n- no list\n**raw**\n```\nend")).toBe("<pre>- no list\n**raw**</pre><p>end</p>");
});

test("HTML is shown, not run", () => {
  expect(html('<img src=x onerror="alert(1)"> `<b>`')).toBe(
    '<p>&lt;img src=x onerror="alert(1)"&gt; <code>&lt;b&gt;</code></p>',
  );
});

test("TeX is left as it is written", () => {
  for (const text of [
    "``quoted'' and ``again''",
    "the `one' and the `other'",
    "$a * b * c$",
    "x_1 and x_2",
    "In\n2024. the year",
    "a - b",
    "2 ** 3 ** 4",
  ])
    expect(parse(text)).toEqual([{ kind: "text", text }]);
  expect(html("``quoted'' and ``again''")).toBe("<p>``quoted'' and ``again''</p>");
  expect(html("the `one' and the `other'")).toBe("<p>the `one' and the `other'</p>");
});

test("an unfinished code block runs to the end", () => {
  expect(html("```\na")).toBe("<pre>a</pre>");
});

test("the beginning in plain words", () => {
  expect(plain("Changed `\\sout`:\n\n- **one**\n> two\n```\nx\n```")).toBe("Changed \\sout: one two x");
  expect(plain("**not `\\sout` here** and `**raw**`")).toBe("not \\sout here and **raw**");
});
