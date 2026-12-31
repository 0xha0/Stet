# Structure of the front end

What every part of `frontend/src` is for, where its data comes from, and the rules between the parts. `npm run check`
tests the rules marked *checked*. How the pages look is in `DESIGN.md`.

## Parts

```
main.tsx                    picks the page from the address
shared/                     no interface: requests, types, messages, preferences, small functions
styles/
  tokens.css                every size, colour, radius, shadow and duration
  base.css                  defaults of the plain HTML elements
ui/                         general parts, which know nothing about documents or issues
home/                       the home page
review/
  ReviewPage                the layout: header, pages, divider, issues; makes the state and hands it to the parts
  Split                     the divider
  common/                   what both sides need: Badge, the number of an issue, and `hovering`, which tells the one under the pointer
  state/                    what the page knows and can do
  header/                   Header (title, version, update, page colours, language), Problem (what went wrong)
  viewer, viewers           what a viewer is, and the viewers by name: the format of the document chooses one
  pages/                    left: the viewer for page images: Pages → Page, ZoomBar
  issues/                   right: IssuePanel
    toolbar/                  Toolbar → StatusFilter, Steps and Place, Toast, SearchBar
    HandOver                  how replies reach the assistant: live or together, and the button for it
    IssueList                 → Tip, Waiting, IssueCard, Empty, Unfiled
    IssueCard                 → OpenIssue → Source, Thread, NewReply, ReplyBox
    Thread                    → Entry, Changed, Note
    ReplyBox                  → Options, Verdicts
    place, motion             how the list keeps or changes what is in view, and how its cards slide
  diff/                     DiffDialog, DiffLines
  shortcuts/                useShortcuts, KeyList
```

| Part | Does | Gets |
|---|---|---|
| `ReviewPage` | places the areas, connects state and parts | the document's name from the address |
| `Header`, `Problem` | say which version is shown and what went wrong | title, version, flags; callbacks |
| `Pages` | a viewer: shows the typeset pages and their marks, takes boxes | the view, the filter, the open issue and the one under the pointer; `onPick`, `onBox`, … |
| `IssuePanel` | puts the toolbar above the list | what the two need |
| `StatusFilter` | the five statuses with their counts | counts, the chosen one |
| `Steps` | previous, next, and the place in the list | what `browse` found |
| `Toast` | what was just done, with undo | the notice |
| `SearchBar` | the search field | the query |
| `IssueList` | the cards and what stands around them; keeps the place when the list changes | what `browse` found, and what the open issue needs |
| `IssueCard` | one issue: number, title, context | the issue, whether the pointer is over it, and for the open one what its reply box needs |
| `OpenIssue` | what an open card holds; `NewReply` tells of a reply that arrived out of view | the issue |
| `Thread`, `Entry` | the replies | the entries, which long ones were unfolded |
| `DiffDialog` | the difference between two versions | what loads it; opened through its `ref` |
| `useShortcuts` | the keys, with the same functions as the buttons | the open issue, the actions |
| `ReplyBox` | text field, options, verdicts, or the button that opens them | the issue, whether the reply is on its way, is being taken back or was refused |

## State

`state/` holds no React component and imports none. One store keeps one immutable object; each module below owns the
fields it names and is the only one to change them; `store.ts` lists them by module. `ReviewPage` reads the object with
`useSyncExternalStore` and hands each part its share.

| Module | Owns | Does |
|---|---|---|
| `document` | `view`, `trouble`, `stale`, `building`, `handover` | loads, polls, merges, builds, fetches differences, hands replies over; says why the document cannot be read |
| `drafts` | `saved` | keeps what is typed until the service has it, and puts it into an answer that is older |
| `replies` | `sending`, `drawn` | sends verdicts and boxes, takes back, deletes; remembers that the author can draw a box |
| `browsing` | `focus`, `last`, `writing`, `refused`, `hot`, `filter`, `query`, `mark`, `unfiledOpen`; which long replies were unfolded, which draws nothing by itself | opens, steps, filters, searches; remembers the place |
| `notices` | `toast`, `problem` | says what was done and what went wrong |
| `review` | nothing | makes the modules, connects them, and hands out one set of actions that stays the same |

`model.ts` has the rules without state: what a filter and a search leave to see (`browse`), what the author can send now
(`sendable`), where the replies to the assistant are (`handing`), how a new view is merged into the old one. What follows from the state is worked out once, in `model.ts`, and
handed on; no part filters the issues again.

State sometimes has to move what is on the screen: scroll to a card, put the cursor into a field. `screen.ts` declares
what it needs as interfaces; `IssueList`, the viewer and `SearchBar` implement them, and `ReviewPage` hands them the refs. A
card gives the list a handle with the elements it measures, so the list looks for nothing inside of cards.

## Rules

1. **Imports point down** (*checked*): page → area → part → `ui` → `shared`. By folder:

   | Folder | May import from |
   |---|---|
   | `shared` | `shared` |
   | `ui` | `ui`, `shared` |
   | `home` | `home`, `ui`, `shared` |
   | `review/state` | `review/state`, `shared` |
   | `review/common`, `review/diff` | itself, `review/state/model`, `ui`, `shared` |
   | `review/header`, `review/pages`, `review/shortcuts` | itself, `review/common`, `review/state/model` and `screen`, `ui`, `shared`; `review/pages` also `review/viewer` |
   | `review/issues` | the same, and `review/diff` |
   | `review/issues/toolbar` | the same as `review/issues`, but not `review/issues` itself |
   | `review/*.tsx` | everything in `review`, `ui`, `shared` |

   The two sides of the page never import each other, and no two files import each other in a circle.
2. **A part gets the data and callbacks it uses**, never the whole state. Callbacks that several layers pass on travel as
   one object whose type names them; each part declares the few it calls.
3. **Styles stay with their part** (*checked*): `Part.tsx` has `Part.module.css`, and nobody else imports that file. A
   parent decides where a child stands, with a wrapper or with margins, width and height on its direct children, and never how
   it looks inside. The program sees only the imports.
4. **Nothing looks for another part's elements** (*checked*): no `document.querySelector`, `getElementById` or
   `closest` across parts, and no simulated click. A part that must be moved or focused offers a function through `ref`.
   A part may measure its own elements; it finds them by `data-` attributes or refs, not by class. The program sees lookups in
   the whole page, by class or by id, and `.click()`; a lookup by attribute that reaches into another part it does not see.
   In `pages/` the files that scroll, zoom and draw find the pages and marks by the attributes that `Page` gives them.
5. **Sizes come from `tokens.css`** (*checked*): font sizes, paddings, margins, gaps, radii, shadows, heights of controls
   and durations. A value that fits no step stands in the style with the comment `/* fixed: why */`. Two need none: `1px`, the
   width of a line, and `1em`, the size of the text around. Animations made in
   code take their times from `shared/motion.ts`, which repeats the tokens; the check compares the two.
6. **One result, one computation.** Lists, counts, neighbours and allowed verdicts come from `state/model.ts`.

The program is `frontend/scripts/structure.mjs`; its table of folders is the one above.

## Where this differs from the order it was planned from

- `common/` holds only the badge and the handlers for the pointer. The divider is part of the layout and stands beside `ReviewPage`.
- `OpenIssue` stands between `IssueCard` and what is in it, so that what belongs to an open issue, such as the notice of a new
  reply, begins and ends with it.
- `Source`, `Tip`, `Empty` and `Unfiled` are parts of their own instead of functions at the end of a larger file.
- The choice of language is a general icon with a list (`ui/ToolSelect`); that it is a language is known to `shared/i18n.ts`.
