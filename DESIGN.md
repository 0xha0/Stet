---
name: Stet
description: Typeset pages on a desk, and beside them the issues that wait for the author's word.
colors:
  review: "#005bc0"
  review-fill: "#0071ec"
  working: "#5f5f64"
  hold: "#7d4e00"
  confirmed: "#17692f"
  change: "#c4271c"
  paper: "#ffffff"
  desk: "#e6e6eb"
  ground: "#f5f5f7"
  card: "#ffffff"
  ink: "#1c1c1e"
  ink-muted: "#5f5f64"
  line: "#d1d1d6"
  mark-added: "#2563eb"
  mark-removed: "#dc2626"
  mark-note: "#d97706"
  mark-quote: "#7c3aed"
  mark-box: "#059669"
  mark-current: "#ffd60a"
  on-fill: "#ffffff"
typography:
  display:
    fontFamily: "-apple-system, BlinkMacSystemFont, PingFang SC, Segoe UI, Microsoft YaHei, Helvetica Neue, sans-serif"
    fontSize: "1.625rem"
    fontWeight: 650
    lineHeight: 1.3
    letterSpacing: "-0.01em"
  title:
    fontFamily: "-apple-system, BlinkMacSystemFont, PingFang SC, Segoe UI, Microsoft YaHei, Helvetica Neue, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 600
    lineHeight: 1.6
  body:
    fontFamily: "-apple-system, BlinkMacSystemFont, PingFang SC, Segoe UI, Microsoft YaHei, Helvetica Neue, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.6
  label:
    fontFamily: "-apple-system, BlinkMacSystemFont, PingFang SC, Segoe UI, Microsoft YaHei, Helvetica Neue, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 400
    lineHeight: 1.6
  number:
    fontFamily: "-apple-system, BlinkMacSystemFont, PingFang SC, Segoe UI, Microsoft YaHei, Helvetica Neue, sans-serif"
    fontSize: "0.6875rem"
    fontWeight: 600
  source:
    fontFamily: "ui-monospace, Menlo, Consolas, monospace"
    fontSize: "0.75rem"
    lineHeight: 1.55
rounded:
  sheet: "2px"
  mark: "4px"
  control: "8px"
  field: "10px"
  card: "12px"
  dialog: "14px"
  round: "999px"
spacing:
  "2": "2px"
  "4": "4px"
  "6": "6px"
  "8": "8px"
  "10": "10px"
  "12": "12px"
  "14": "14px"
  "16": "16px"
  "20": "20px"
  "28": "28px"
  "48": "48px"
components:
  button:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "2px 12px"
    height: "28px"
  button-primary:
    backgroundColor: "{colors.review-fill}"
    textColor: "{colors.on-fill}"
    rounded: "{rounded.control}"
    padding: "4px 16px"
    height: "32px"
  badge:
    backgroundColor: "{colors.review-fill}"
    textColor: "{colors.on-fill}"
    typography: "{typography.number}"
    rounded: "{rounded.round}"
    height: "20px"
  card-issue:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink}"
    rounded: "{rounded.card}"
    padding: "10px 14px"
  input-reply:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink}"
    rounded: "{rounded.field}"
    padding: "8px 12px"
    height: "40px"
---

# Design System: Stet

`frontend/src/styles/tokens.css` is the one place where sizes, colours, corners, shadows and durations are written out;
the values here are the same ones, in the light scheme. The names of the colours, the North Star and the named rules
were inferred from the code, not chosen by the author; change them freely.

## Overview

**Creative North Star: "The Desk"**

The author's typeset pages lie on a desk, and the notes on them lie beside it. The pages are the only thing on the
screen that looks like an object: white paper, a hairline corner, a soft shadow, on a surface a shade darker than the
rest. Everything else is quiet system furniture in the system's own type, so that the eye goes to the paper first and
to the open issue second.

Colour says where something stands and nothing else. An issue has the same number and the same colour on the page and
in the list, and pointing at one lights up the other.

**Key Characteristics:**
- Two panes: pages left, issues right; below 640 px wide, pages above, issues below.
- One accent, used for what waits for the author and for the one action that stands out.
- Tints of the status colour instead of icons and labels, wherever the filter already names the status.
- Short, interruptible motion that shows where something went; none for steps taken from the keyboard.
- What comes in by itself flashes three times: the card, its number on the page and the count of its status, or the
  reply in an open issue. The words "New reply" and a dot stay until the issue is opened, also without motion.

## Colors

Neutral greys with one blue, and three status colours that are dark enough to be read as text.

### Primary
- **Review blue** (`#005bc0`, dark `#6cb8ff`): waiting for the author; links, focus rings, the open card's border.
- **Review fill** (`#0071ec`, dark `#0974df`): the same blue under white text: the primary button and the numbers of
  issues that wait for the author.

### Secondary
- **Working grey** (`#5f5f64`, dark `#b4b4b9`): with the assistant.
- **Hold amber** (`#7d4e00`, dark `#ffb340`): on hold; also "the source has changed".
- **Confirmed green** (`#17692f`, dark `#4ad968`): closed; also a finished step and copied text.
- **Change red** (`#c4271c`, dark `#ff8f87`): errors and removed lines of a diff, never a status.

### Tertiary
Marks on the page are strokes of a highlighter: added blue (`#2563eb`), removed red (`#dc2626`), note amber
(`#d97706`), quote violet (`#7c3aed`), drawn box green (`#059669`), each mixed into the paper at 16% (20% in the dark).
The marks of the current issue are yellow (`#ffd60a`) instead: 55% for the open one, 28% for the one under the pointer (34%
and 18% in the dark). The others stay as they are.

The marks of a confirmed issue have no tint, and what the author printed in colour there loses 60% of its saturation, so that
it reads almost as plain text. Its number stays, in green. Under the pointer and open it is yellow like any other, with the
printed colours back; once its text changes it waits for the author again and looks like it.

### Neutral
- **Paper** (`#fff`, dark `#1f1f1f`): the typeset page. **Desk** (`#e6e6eb`, dark `#121214`): what it lies on.
- **Ground** (`#f5f5f7`, dark `#1c1c1e`): behind the list. **Card** (`#fff`, dark `#2c2c2e`): cards, header, fields.
- **Ink** (`#1c1c1e`, dark `#f5f5f7`), **muted ink** (`#5f5f64`, dark `#b4b4b9`), **line** (`#d1d1d6`, dark `#48484a`).

### Named Rules
**The Status Rule.** A colour of status is set once, as `--s` on the element that has the status
(`data-turn`); everything inside is mixed from it.

**The Yellow Rule.** Yellow says "this is the one you are looking at" and nothing else: no status, no kind of mark and no
control has it; only the app's icon does. Papers print changes in red and blue themselves, so a stronger red or blue would not stand out among them.

**The Printed Colour Rule.** In the dark scheme pages turn dark by lightness only: hues stay, photographs are shown as
they are, and one switch in the header shows the page as printed.

## Typography

**Body Font:** the system's own (`-apple-system`, PingFang SC for Chinese). **Mono:** `ui-monospace`, for TeX source,
code in replies and diffs only.

### Hierarchy
- **Display** (650, 1.625rem, 1.3): the heading of the home page, nowhere else.
- **Title** (600, 0.9375rem): the document in the header; counts in the filter; steps on the home page.
- **Body** (400, 0.875rem, 1.6; 600 for the title of an issue, at most two lines while it is closed): replies, up to
  44em wide.
- **Label** (400 or 600, 0.75rem): facts under a title, times, hints.
- **Number** (600, 0.6875rem): badges.

Numbers that change in place are tabular.

## Layout

Paddings, margins and gaps come in eleven steps: 2, 4, 6, 8, 10, 12, 14, 16, 20, 28 and 48 px, each named after its size
(`--space-8`). Up to 6 px holds together what is one thing, 8 to 12 px separates the parts of a card, 14 and 16 px are the
inside of cards and dialogs, 20 px and more separate sections. A larger distance is a sum of steps.

The review page fills the window and never scrolls as a whole; the pages and the list scroll on their own. The divider
starts at 56% (45% of the height below 640 px) and is remembered. The list has 12 px at its sides, 8 px between cards,
and 14 px inside a card. The home page is one column of at most 760 px.

The reply box of the open issue is fixed to the bottom of the list, its title to the top; the thread scrolls between
them. In a list lower than 420 px the title scrolls away, the box starts as one row, and options stand side by side.

## Elevation & Depth

Flat, with depth from tone: desk, ground, card. Four things cast a shadow.

- **Paper** (`0 1px 2px rgb(0 0 0 / .12), 0 6px 20px rgb(0 0 0 / .10)`): typeset pages, on the desk and on the home page.
- **Raised** (`0 1px 4px rgb(0 0 0 / .14)`): the thumb of a row of choices, the zoom over the pages.
- **Floating** (`0 2px 10px rgb(0 0 0 / .16)`): "New reply", which lies over what is being read.
- **Dialog** (`0 0 0 1px var(--line), 0 24px 64px rgb(0 0 0 / .3)`): the diff and the shortcuts.

A ring without blur is a border drawn outside, not a shadow: the focus of a field, the open card.

## Shapes

Radii grow with the size of the thing: 2 px for a sheet, 4 px for marks and code, 8 px for controls, 10 px for fields and
replies, 12 px for cards, 14 px for dialogs; badges are round at the ends. Borders are 1 px; the open card has 2 px in its status colour. A quote in a reply has a 3 px line
at its side, as in any typeset text; nothing else does.

## Components

### Buttons
Heights come in six steps: 24 px inside a note, 28 px as a rule, 32 px for icons and verdicts, 36 px where room is short,
40 px for fields, options and fingers, 44 px where a finger has nothing else to aim at.

Plain and compact: 28 px high, card colour, 1 px line. They sink to 96% when pressed. The primary button is filled
blue, and there is at most one per issue: Confirm while the box is empty, Change once something is written. "Quiet"
buttons are blue words. Settings in the header are icons with a tooltip. On touch, buttons grow to 40 or 44 px.

### Badges
The number of an issue in a pill 20 px high: filled blue when it waits for the author, else tinted with its status.

### Issue card
Closed, it is tinted with its status (6%) and shows a title of up to two lines and one line of context. Open, it turns
to plain card colour for reading, with a border in the status colour.

### Replies
One bordered block per reply, strung on a 2 px line; the author's are tinted blue. Lists, quotes, code and bold words
are formatted. A verdict without words is a single line. Replies the assistant has superseded fold to two lines, but
never while they are being read.

### Options
A question of the assistant shows its options as full-width rows with their digit; the recommended one is tinted.

### Fields
Card or ground colour, 1 px line, 10 px corners. Focus is a blue border with a soft 3 px ring.

### Handing over
A line below the list, always in the same place: the choice between together and live, where the replies are, and the button.
The button is primary once nothing is left to review.

### Filter
One row of choices with a sliding thumb: the count above, the status below.

## Do's and Don'ts

### Do:
- **Do** keep text at 4.5:1 or more on every surface, in both schemes; check when a tint changes.
- **Do** mix tints from the tokens with `color-mix`, so that both schemes follow.
- **Do** animate only `transform`, `opacity` and `clip-path`, with `cubic-bezier(.16, 1, .3, 1)`: 60 ms for a press, 120 ms
  for a change of colour, 180 ms for something small, 260 ms for a card. 400 ms only for what should be noticed once: copied
  text, a number whose status has changed.
- **Do** take sizes from `tokens.css`; where one fits no step, say why beside it with `/* fixed: … */`.
- **Do** put new words into `src/stet/web/locales/`, in both languages.

### Don't:
- **Don't** move what the author reads or types in: news from the service arrive around it.
- **Don't** let anything float over the buttons of an issue.
- **Don't** animate steps from the keyboard or typing.
- **Don't** use a status colour for decoration, or a second accent; yellow belongs to the current issue on a page.
- **Don't** add another icon set; icons are one path on a 16 px grid in `ui/Icon.tsx`.
