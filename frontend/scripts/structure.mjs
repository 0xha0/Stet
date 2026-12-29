// Tests the rules of docs/frontend-structure.md that a program can test. Part of `npm run check`.
import { readdirSync, readFileSync } from "node:fs";
import { dirname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";

const SRC = fileURLToPath(new URL("../src", import.meta.url));
const problems = [];
const report = (file, at, what) =>
  problems.push(`src/${file}:${text.get(file).slice(0, at).split("\n").length}  ${what}`);

// What the files of a folder may import: a file, or everything in and below a folder. An entry with a file name is for
// that file.
const PARTS = ["review/common", "review/state/model.ts", "ui", "shared"];
const AREA = [...PARTS, "review/state/screen.ts"];
const MAY_IMPORT = {
  "main.tsx": ["home", "review/ReviewPage.tsx", "styles"],
  shared: ["shared"],
  ui: ["ui", "shared"],
  home: ["home", "ui", "shared"],
  "review/state": ["review/state", "shared"],
  "review/common": ["review/common", ...PARTS],
  "review/diff": ["review/diff", ...PARTS],
  "review/header": ["review/header", ...AREA],
  "review/pages": ["review/pages", "review/viewer.ts", ...AREA],
  "review/shortcuts": ["review/shortcuts", ...AREA],
  "review/issues": ["review/issues", "review/diff", ...AREA],
  "review/issues/toolbar": ["review/issues/toolbar", ...AREA],
  review: ["review", "ui", "shared"],
};
const under = (file, folder) => file === folder || file.startsWith(`${folder}/`);

// These properties take their values from tokens.css.
const GOVERNED = new RegExp(
  `^(${[
    "font(-size)?",
    "(padding|margin).*",
    "(row-|column-)?gap",
    "border(-.*)?-radius",
    "box-shadow",
    "(min-|max-)?height",
    "(transition|animation)(-duration|-delay)?",
  ].join("|")})$`,
);
// 1px is the width of a line, and what a corner inside of one is smaller by; 1em is the size of the text around.
const WRITTEN = /(?<![\w.])(?!1(px|em)\b)\.?\d[\d.]*(px|rem|em|ms|s)\b/;

const files = readdirSync(SRC, { recursive: true })
  .map((name) => name.replaceAll("\\", "/"))
  .filter((name) => /\.(tsx?|css)$/.test(name) && !/\.test\.|test-setup|test-page|fake-service|\.d\.ts$/.test(name));
const text = new Map(files.map((file) => [file, readFileSync(join(SRC, file), "utf8")]));

/** Take the comments out and leave everything else where it is. */
const bare = (source, comment) => source.replace(comment, (found) => found.replace(/[^\n]/g, " "));

const imports = new Map();
for (const [file, source] of text) {
  if (!/\.tsx?$/.test(file)) continue;
  const code = bare(source, /\/\*[\s\S]*?\*\/|(?<=^|\s)\/\/.*$/gm);
  const found = [];
  imports.set(file, found);

  for (const { 1: name, index } of code.matchAll(/(?:\bfrom|\bimport)\s*\(?\s*["']([^"']+)["']/g)) {
    if (!name.startsWith(".")) {
      if (under(file, "review/state") && name === "react")
        report(file, index, "the state does not depend on React components");
      continue;
    }
    if (name.endsWith(".json")) continue; // the messages, which the service reads too
    const path = normalize(join(dirname(file), name));
    const target = [path, `${path}.ts`, `${path}.tsx`].find((candidate) => text.has(candidate));
    if (!target) {
      report(file, index, `cannot find ${name}`);
      continue;
    }
    found.push(target);
    if (target.endsWith(".module.css")) {
      if (target.replace(/\.module\.css$/, "") !== file.replace(/\.tsx?$/, ""))
        report(file, index, `${name} belongs to another part`);
      continue;
    }
    const folder = file in MAY_IMPORT ? file : dirname(file);
    if (!(folder in MAY_IMPORT))
      report(
        file,
        index,
        "no rule says what this folder may import; add it to the script and to docs/frontend-structure.md",
      );
    else if (!MAY_IMPORT[folder].some((allowed) => under(target, allowed)))
      report(file, index, `${folder} may not import ${target}`);
  }

  const forbid = (pattern, what) => {
    for (const { index } of code.matchAll(pattern)) report(file, index, what);
  };
  forbid(/\bdocument\s*\.\s*(querySelector|getElement)/g, "looks through the whole page; use a ref or a handle");
  forbid(/\.click\(\)/g, "clicks for the author; call the function that the click calls");
  forbid(
    /\b(querySelector(All)?|closest|matches)(<[^(]*>)?\(\s*["'`][^"'`]*[.#][A-Za-z]/g,
    "finds an element by its class or id; use a ref or a data attribute",
  );
  if (file !== "shared/motion.ts") forbid(/\bduration:\s*[\d.]/g, "writes a duration; use TIME");
}

// No two files need each other, directly or in a circle.
const done = new Set();
const visit = (file, path) => {
  if (path.includes(file))
    return void problems.push(
      `src/${file}  imports itself in a circle: ${[...path.slice(path.indexOf(file)), file].join(" → ")}`,
    );
  if (done.has(file)) return;
  for (const next of imports.get(file) ?? []) visit(next, [...path, file]);
  done.add(file);
};
for (const file of imports.keys()) visit(file, []);

for (const [file, source] of text) {
  if (!file.endsWith(".css")) continue;
  if (
    file.endsWith(".module.css")
      ? !["ts", "tsx"].some((kind) => text.has(file.replace(/module\.css$/, kind)))
      : !file.startsWith("styles/")
  )
    report(file, 0, "has no part of the same name beside it");
  if (file === "styles/tokens.css") continue;
  // a comment `fixed: why` after a declaration gives the reason for a value of its own
  const code = bare(source, /\/\*(?! fixed: \S)[\s\S]*?\*\//g);
  for (const { 1: property, 2: value, 3: reason, index } of code.matchAll(
    /(?<=[{;\s])([\w-]+)\s*:\s*([^;{}]+)[;}]?(\s*\/\* fixed: )?/g,
  )) {
    if (GOVERNED.test(property) && WRITTEN.test(value) && !reason)
      report(file, index, `${property}:${value.trim()} is written out; use a token, or say why with /* fixed: … */`);
  }
}

// The durations that animations in code use are those of the styles.
const tokens = Object.fromEntries(
  [...text.get("styles/tokens.css").matchAll(/--time-(\w+):\s*(\d+)ms/g)].map(({ 1: name, 2: ms }) => [name, ms]),
);
const spaced = (value) => value.replace(/\s|\b0(?=\.)/g, "");
const easing = text.get("styles/tokens.css").match(/--ease-out:([^;]+);/)[1];
const motion = text.get("shared/motion.ts");
const times = motion.match(/TIME = \{([^}]*)\}/);
for (const { 1: name, 2: ms } of times[1].matchAll(/(\w+): (\d+)/g)) {
  if (tokens[name] !== ms)
    report("shared/motion.ts", times.index, `TIME.${name} is ${ms}, but --time-${name} is ${tokens[name]}`);
}

const out = motion.match(/OUT = "([^"]+)"/);
if (spaced(out[1]) !== spaced(easing))
  report("shared/motion.ts", out.index, `OUT is ${out[1]}, but --ease-out is ${easing}`);

if (problems.length) {
  console.error(problems.sort().join("\n"));
  console.error(`\n${problems.length} against the rules of docs/frontend-structure.md`);
  process.exit(1);
}
console.log(`${files.length} files follow the rules of docs/frontend-structure.md`);
